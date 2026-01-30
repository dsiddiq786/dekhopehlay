"""
3D Model Generation Service

Integrates with AI image-to-3D APIs to automatically generate
3D models from food photos.

Supported providers:
- Meshy AI (primary)
- Tripo AI (fallback)
- Local placeholder generation (development)
"""

import httpx
import asyncio
import logging
from typing import Optional, Dict, Any
from uuid import UUID
from enum import Enum
from datetime import datetime

from app.core.config import settings

logger = logging.getLogger(__name__)


class ModelGenerationProvider(str, Enum):
    MESHY = "meshy"
    TRIPO = "tripo"
    PLACEHOLDER = "placeholder"


class ModelGenerationStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class ModelGenerationService:
    """Service for generating 3D models from images using AI APIs."""

    def __init__(self):
        self.meshy_api_key = getattr(settings, 'MESHY_API_KEY', None)
        self.tripo_api_key = getattr(settings, 'TRIPO_API_KEY', None)
        self.meshy_base_url = "https://api.meshy.ai/v2"
        self.tripo_base_url = "https://api.tripo3d.ai/v2/openapi"

    def get_active_provider(self) -> ModelGenerationProvider:
        """Determine which provider to use based on available API keys."""
        if self.meshy_api_key:
            return ModelGenerationProvider.MESHY
        elif self.tripo_api_key:
            return ModelGenerationProvider.TRIPO
        else:
            return ModelGenerationProvider.PLACEHOLDER

    async def generate_3d_model(
        self,
        image_url: str,
        item_name: str,
        item_id: Optional[UUID] = None,
    ) -> Dict[str, Any]:
        """
        Start 3D model generation from an image.
        
        Returns a task/job ID that can be polled for status.
        """
        provider = self.get_active_provider()
        
        logger.info(f"Starting 3D generation for '{item_name}' using {provider.value}")
        
        if provider == ModelGenerationProvider.MESHY:
            return await self._generate_with_meshy(image_url, item_name)
        elif provider == ModelGenerationProvider.TRIPO:
            return await self._generate_with_tripo(image_url, item_name)
        else:
            return await self._generate_placeholder(image_url, item_name)

    async def _generate_with_meshy(
        self,
        image_url: str,
        item_name: str,
    ) -> Dict[str, Any]:
        """Generate 3D model using Meshy AI API."""
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                # Step 1: Create image-to-3D task
                response = await client.post(
                    f"{self.meshy_base_url}/image-to-3d",
                    headers={
                        "Authorization": f"Bearer {self.meshy_api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "image_url": image_url,
                        "enable_pbr": True,  # Physical-based rendering for better quality
                        "ai_model": "meshy-4",  # Latest model
                        "topology": "quad",  # Better for AR
                        "target_polycount": 30000,  # Optimized for mobile
                    }
                )
                
                if response.status_code == 202 or response.status_code == 200:
                    data = response.json()
                    return {
                        "provider": ModelGenerationProvider.MESHY.value,
                        "task_id": data.get("result"),
                        "status": ModelGenerationStatus.PROCESSING.value,
                        "message": "3D model generation started",
                    }
                else:
                    logger.error(f"Meshy API error: {response.status_code} - {response.text}")
                    return {
                        "provider": ModelGenerationProvider.MESHY.value,
                        "task_id": None,
                        "status": ModelGenerationStatus.FAILED.value,
                        "message": f"API error: {response.status_code}",
                        "error": response.text,
                    }
                    
            except Exception as e:
                logger.exception(f"Meshy API exception: {e}")
                return {
                    "provider": ModelGenerationProvider.MESHY.value,
                    "task_id": None,
                    "status": ModelGenerationStatus.FAILED.value,
                    "message": str(e),
                }

    async def check_meshy_status(self, task_id: str) -> Dict[str, Any]:
        """Check the status of a Meshy generation task."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.get(
                    f"{self.meshy_base_url}/image-to-3d/{task_id}",
                    headers={
                        "Authorization": f"Bearer {self.meshy_api_key}",
                    }
                )
                
                if response.status_code == 200:
                    data = response.json()
                    status = data.get("status", "").upper()
                    
                    result = {
                        "task_id": task_id,
                        "provider": ModelGenerationProvider.MESHY.value,
                        "progress": data.get("progress", 0),
                    }
                    
                    if status == "SUCCEEDED":
                        result["status"] = ModelGenerationStatus.COMPLETED.value
                        result["model_url"] = data.get("model_urls", {}).get("glb")
                        result["thumbnail_url"] = data.get("thumbnail_url")
                    elif status == "FAILED":
                        result["status"] = ModelGenerationStatus.FAILED.value
                        result["message"] = data.get("task_error", {}).get("message", "Generation failed")
                    elif status in ["PENDING", "IN_PROGRESS"]:
                        result["status"] = ModelGenerationStatus.PROCESSING.value
                        result["message"] = f"Processing... {data.get('progress', 0)}%"
                    else:
                        result["status"] = ModelGenerationStatus.PROCESSING.value
                    
                    return result
                else:
                    return {
                        "task_id": task_id,
                        "status": ModelGenerationStatus.FAILED.value,
                        "message": f"Status check failed: {response.status_code}",
                    }
                    
            except Exception as e:
                logger.exception(f"Meshy status check exception: {e}")
                return {
                    "task_id": task_id,
                    "status": ModelGenerationStatus.FAILED.value,
                    "message": str(e),
                }

    async def _generate_with_tripo(
        self,
        image_url: str,
        item_name: str,
    ) -> Dict[str, Any]:
        """Generate 3D model using Tripo AI API."""
        import base64
        
        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                # First, download the image and convert to base64
                # This is more reliable than passing URL directly
                
                # Convert localhost URLs to internal Docker network URLs
                # localhost:9000 -> minio:9000 (for MinIO access from container)
                internal_url = image_url.replace("localhost:9000", "minio:9000").replace("127.0.0.1:9000", "minio:9000")
                logger.info(f"Downloading image from: {internal_url} (original: {image_url})")
                
                image_data = None
                file_type = "jpg"
                
                try:
                    # Download image using internal URL
                    img_response = await client.get(internal_url, timeout=30.0)
                    if img_response.status_code == 200:
                        image_data = img_response.content
                        
                        # Detect file type from content-type or URL
                        content_type = img_response.headers.get("content-type", "")
                        if "png" in content_type or image_url.lower().endswith(".png"):
                            file_type = "png"
                        elif "webp" in content_type or image_url.lower().endswith(".webp"):
                            file_type = "webp"
                        else:
                            file_type = "jpg"
                        
                        logger.info(f"Downloaded image: {len(image_data)} bytes, type: {file_type}")
                except Exception as e:
                    logger.warning(f"Failed to download image for base64: {e}, trying URL method")
                
                # Prepare request - prefer base64 if we have the image data
                if image_data:
                    image_base64 = base64.b64encode(image_data).decode('utf-8')
                    request_json = {
                        "type": "image_to_model",
                        "file": {
                            "type": "base64",
                            "data": image_base64,
                            "file_type": file_type,
                        },
                    }
                else:
                    # Fallback to URL method
                    request_json = {
                        "type": "image_to_model",
                        "file": {
                            "type": "url",
                            "url": image_url,
                        },
                    }
                
                # Create task
                response = await client.post(
                    f"{self.tripo_base_url}/task",
                    headers={
                        "Authorization": f"Bearer {self.tripo_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=request_json,
                    timeout=60.0,
                )
                
                if response.status_code == 200:
                    data = response.json()
                    if data.get("code") == 0:
                        return {
                            "provider": ModelGenerationProvider.TRIPO.value,
                            "task_id": data.get("data", {}).get("task_id"),
                            "status": ModelGenerationStatus.PROCESSING.value,
                            "message": "3D model generation started",
                        }
                    else:
                        return {
                            "provider": ModelGenerationProvider.TRIPO.value,
                            "task_id": None,
                            "status": ModelGenerationStatus.FAILED.value,
                            "message": data.get("message", "Unknown error"),
                        }
                else:
                    logger.error(f"Tripo API error: {response.status_code} - {response.text}")
                    # Parse error message from response
                    error_message = f"API error: {response.status_code}"
                    try:
                        error_data = response.json()
                        if "message" in error_data:
                            error_message = error_data["message"]
                        if "suggestion" in error_data:
                            error_message += f" - {error_data['suggestion']}"
                    except:
                        pass
                    return {
                        "provider": ModelGenerationProvider.TRIPO.value,
                        "task_id": None,
                        "status": ModelGenerationStatus.FAILED.value,
                        "message": error_message,
                        "error": error_message,
                    }
                    
            except Exception as e:
                logger.exception(f"Tripo API exception: {e}")
                return {
                    "provider": ModelGenerationProvider.TRIPO.value,
                    "task_id": None,
                    "status": ModelGenerationStatus.FAILED.value,
                    "message": str(e),
                }

    async def check_tripo_status(self, task_id: str) -> Dict[str, Any]:
        """Check the status of a Tripo generation task."""
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.get(
                    f"{self.tripo_base_url}/task/{task_id}",
                    headers={
                        "Authorization": f"Bearer {self.tripo_api_key}",
                    }
                )
                
                if response.status_code == 200:
                    data = response.json()
                    if data.get("code") == 0:
                        task_data = data.get("data", {})
                        status = task_data.get("status", "").lower()
                        
                        result = {
                            "task_id": task_id,
                            "provider": ModelGenerationProvider.TRIPO.value,
                            "progress": task_data.get("progress", 0),
                        }
                        
                        if status == "success":
                            result["status"] = ModelGenerationStatus.COMPLETED.value
                            # Get GLB download URL - Tripo uses pbr_model for the GLB file
                            output = task_data.get("output", {})
                            # Try pbr_model first (newer API), then model (older API)
                            result["model_url"] = output.get("pbr_model") or output.get("model")
                            
                            # Also check in result object
                            result_obj = task_data.get("result", {})
                            if not result["model_url"] and result_obj:
                                pbr_result = result_obj.get("pbr_model", {})
                                if isinstance(pbr_result, dict):
                                    result["model_url"] = pbr_result.get("url")
                                elif isinstance(pbr_result, str):
                                    result["model_url"] = pbr_result
                            
                            logger.info(f"Tripo 3D generation completed: {result['model_url']}")
                        elif status == "failed":
                            result["status"] = ModelGenerationStatus.FAILED.value
                            result["message"] = "Generation failed"
                        else:
                            result["status"] = ModelGenerationStatus.PROCESSING.value
                            result["message"] = f"Processing... {task_data.get('progress', 0)}%"
                        
                        return result
                        
                return {
                    "task_id": task_id,
                    "status": ModelGenerationStatus.FAILED.value,
                    "message": "Status check failed",
                }
                
            except Exception as e:
                logger.exception(f"Tripo status check exception: {e}")
                return {
                    "task_id": task_id,
                    "status": ModelGenerationStatus.FAILED.value,
                    "message": str(e),
                }

    async def _generate_placeholder(
        self,
        image_url: str,
        item_name: str,
    ) -> Dict[str, Any]:
        """
        Generate a placeholder 3D model for development/demo.
        
        Uses free sample 3D models for demo purposes.
        """
        logger.warning("Using placeholder 3D generation (no API key configured or API has no credits)")
        
        # Sample 3D models for demo (from Google's model-viewer examples and free CDNs)
        # These are free, high-quality GLB models for demonstration
        demo_models = [
            "https://modelviewer.dev/shared-assets/models/Astronaut.glb",
            "https://modelviewer.dev/shared-assets/models/NeilArmstrong.glb",
            "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Models/master/2.0/Avocado/glTF-Binary/Avocado.glb",
            "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Models/master/2.0/Duck/glTF-Binary/Duck.glb",
            "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Models/master/2.0/FlightHelmet/glTF-Binary/FlightHelmet.glb",
        ]
        
        # Pick a model based on item name hash for consistency
        import hashlib
        model_index = int(hashlib.md5(item_name.encode()).hexdigest(), 16) % len(demo_models)
        demo_model_url = demo_models[model_index]
        
        # Simulate async processing
        await asyncio.sleep(2)  # Simulate processing time
        
        return {
            "provider": ModelGenerationProvider.PLACEHOLDER.value,
            "task_id": "demo_" + item_name.lower().replace(" ", "_"),
            "status": ModelGenerationStatus.COMPLETED.value,
            "message": "Demo 3D model (purchase API credits for real 3D generation)",
            "model_url": demo_model_url,
            "is_placeholder": True,
        }

    async def check_generation_status(
        self,
        task_id: str,
        provider: str,
    ) -> Dict[str, Any]:
        """Check generation status based on provider."""
        if provider == ModelGenerationProvider.MESHY.value:
            return await self.check_meshy_status(task_id)
        elif provider == ModelGenerationProvider.TRIPO.value:
            return await self.check_tripo_status(task_id)
        else:
            return {
                "task_id": task_id,
                "status": ModelGenerationStatus.COMPLETED.value,
                "is_placeholder": True,
            }


# Singleton instance
model_generation_service = ModelGenerationService()
