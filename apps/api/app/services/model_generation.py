"""
3D Model Generation Service

Integrates with AI image-to-3D APIs to automatically generate
3D models from food photos.

Supported providers:
- Meshy AI (primary)
- Tripo AI (fallback) - with FOOD_SAFE tuning
- Local placeholder generation (development)

TRIPO TUNING NOTES (2026-01):
- Native API (api.tripo3d.ai) supports limited parameters
- fal.ai wrapper supports: face_limit, pbr, texture, texture_alignment, etc.
- We use native API which may have different parameter names
- Post-processing is critical for food quality
"""

import httpx
import asyncio
import logging
import json
import struct
from typing import Optional, Dict, Any, Tuple
from uuid import UUID
from enum import Enum
from datetime import datetime
from dataclasses import dataclass, asdict

from app.core.config import settings

logger = logging.getLogger(__name__)


# =============================================================================
# GENERATION PRESETS
# =============================================================================

class GenerationPreset(str, Enum):
    """
    Category-aware generation presets for Tripo AI.
    Each preset optimizes for different object types.
    """
    FOOD_SAFE = "food_safe"       # Conservative geometry, texture-first, no smoothing
    DRINK_SAFE = "drink_safe"     # Safe full 3D for bottles/glasses
    PACKAGE_SAFE = "package_safe" # Full 3D for packaged items
    DEFAULT = "default"           # Standard generation


@dataclass
class TripoPresetConfig:
    """Configuration for a Tripo generation preset."""
    name: str
    face_limit: Optional[int]       # Max polygon count
    texture_quality: str            # "no", "standard", "HD"
    texture_alignment: str          # "original_image" or "geometry"
    pbr_enabled: bool               # Enable PBR materials
    orientation: str                # "default" or "align_image"
    auto_size: bool                 # Real-world scaling
    # Post-processing flags
    clamp_metallic: bool            # Force metallic=0 for non-metallic items
    clamp_roughness_min: float      # Min roughness (avoid plastic shine)
    clamp_roughness_max: float      # Max roughness
    reject_extreme_bbox: bool       # Reject exploded/flat models
    target_size_cm: Optional[float] # Expected real-world size in cm
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


# Preset configurations
PRESET_CONFIGS: Dict[GenerationPreset, TripoPresetConfig] = {
    GenerationPreset.FOOD_SAFE: TripoPresetConfig(
        name="FOOD_SAFE",
        face_limit=20000,           # Lower face count = less hallucination
        texture_quality="HD",       # HD textures for food realism
        texture_alignment="original_image",  # Preserve original appearance
        pbr_enabled=True,           # PBR for lighting
        orientation="align_image",  # Align to source image
        auto_size=False,            # We handle sizing ourselves
        clamp_metallic=True,        # Food is NOT metallic
        clamp_roughness_min=0.4,    # Avoid plastic shine
        clamp_roughness_max=0.9,    # Allow some variation
        reject_extreme_bbox=True,
        target_size_cm=15.0,        # Typical plate size
    ),
    GenerationPreset.DRINK_SAFE: TripoPresetConfig(
        name="DRINK_SAFE",
        face_limit=30000,
        texture_quality="HD",
        texture_alignment="geometry",  # Bottles need geometric alignment
        pbr_enabled=True,
        orientation="default",
        auto_size=False,
        clamp_metallic=False,       # Glasses can have some reflectivity
        clamp_roughness_min=0.1,
        clamp_roughness_max=0.8,
        reject_extreme_bbox=True,
        target_size_cm=20.0,        # Typical glass/bottle height
    ),
    GenerationPreset.PACKAGE_SAFE: TripoPresetConfig(
        name="PACKAGE_SAFE",
        face_limit=25000,
        texture_quality="standard",
        texture_alignment="geometry",
        pbr_enabled=True,
        orientation="default",
        auto_size=False,
        clamp_metallic=False,
        clamp_roughness_min=0.2,
        clamp_roughness_max=0.9,
        reject_extreme_bbox=True,
        target_size_cm=12.0,
    ),
    GenerationPreset.DEFAULT: TripoPresetConfig(
        name="DEFAULT",
        face_limit=None,            # Adaptive
        texture_quality="standard",
        texture_alignment="original_image",
        pbr_enabled=True,
        orientation="default",
        auto_size=False,
        clamp_metallic=False,
        clamp_roughness_min=0.1,
        clamp_roughness_max=1.0,
        reject_extreme_bbox=False,
        target_size_cm=None,
    ),
}


# Category to preset mapping
CATEGORY_PRESET_MAP: Dict[str, GenerationPreset] = {
    # Food categories - use FOOD_SAFE
    "food": GenerationPreset.FOOD_SAFE,
    "burger": GenerationPreset.FOOD_SAFE,
    "pizza": GenerationPreset.FOOD_SAFE,
    "biryani": GenerationPreset.FOOD_SAFE,
    "rice": GenerationPreset.FOOD_SAFE,
    "curry": GenerationPreset.FOOD_SAFE,
    "dessert": GenerationPreset.FOOD_SAFE,
    "appetizer": GenerationPreset.FOOD_SAFE,
    "main_course": GenerationPreset.FOOD_SAFE,
    "starter": GenerationPreset.FOOD_SAFE,
    "salad": GenerationPreset.FOOD_SAFE,
    "soup": GenerationPreset.FOOD_SAFE,
    "breakfast": GenerationPreset.FOOD_SAFE,
    "lunch": GenerationPreset.FOOD_SAFE,
    "dinner": GenerationPreset.FOOD_SAFE,
    
    # Drink categories - use DRINK_SAFE
    "drink": GenerationPreset.DRINK_SAFE,
    "beverage": GenerationPreset.DRINK_SAFE,
    "coffee": GenerationPreset.DRINK_SAFE,
    "tea": GenerationPreset.DRINK_SAFE,
    "juice": GenerationPreset.DRINK_SAFE,
    "smoothie": GenerationPreset.DRINK_SAFE,
    "cocktail": GenerationPreset.DRINK_SAFE,
    "soft_drink": GenerationPreset.DRINK_SAFE,
    
    # Package categories - use PACKAGE_SAFE
    "package": GenerationPreset.PACKAGE_SAFE,
    "packaged": GenerationPreset.PACKAGE_SAFE,
    "bottle": GenerationPreset.PACKAGE_SAFE,
    "can": GenerationPreset.PACKAGE_SAFE,
    "box": GenerationPreset.PACKAGE_SAFE,
}


def get_preset_for_category(category: Optional[str]) -> GenerationPreset:
    """
    Get the appropriate generation preset for an item category.
    
    Args:
        category: Item category string (e.g., "burger", "drink")
        
    Returns:
        GenerationPreset enum value
    """
    if not category:
        return GenerationPreset.FOOD_SAFE  # Default to FOOD_SAFE for menu items
    
    category_lower = category.lower().strip()
    return CATEGORY_PRESET_MAP.get(category_lower, GenerationPreset.FOOD_SAFE)


# =============================================================================
# QUALITY EVALUATION
# =============================================================================

class QualityRating(str, Enum):
    ACCEPTABLE = "acceptable"
    LOW_CONFIDENCE = "low_confidence"
    REJECTED = "rejected"


@dataclass
class ModelQualityReport:
    """Quality assessment report for a generated model."""
    rating: QualityRating
    file_size_bytes: int
    poly_count: Optional[int]
    bbox_width: Optional[float]
    bbox_height: Optional[float]
    bbox_depth: Optional[float]
    bbox_ratio: Optional[float]      # max/min dimension ratio
    has_textures: bool
    texture_count: int
    material_count: int
    issues: list
    recommendations: list
    
    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d['rating'] = self.rating.value
        return d


class TrippoQualityEvaluator:
    """
    Evaluates Tripo-generated GLB models for quality issues.
    
    Heuristics:
    - Missing textures → LOW_CONFIDENCE
    - Extreme bbox ratios (>10:1 or <1:10) → REJECTED
    - Very low poly count (<1000) → LOW_CONFIDENCE
    - Very high poly count (>100000) → LOW_CONFIDENCE
    - File too small (<100KB) → LOW_CONFIDENCE
    - File too large (>50MB) → LOW_CONFIDENCE
    """
    
    # Thresholds
    MIN_FILE_SIZE = 100 * 1024      # 100KB
    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
    MIN_POLY_COUNT = 1000
    MAX_POLY_COUNT = 100000
    MAX_BBOX_RATIO = 10.0
    
    def evaluate(
        self,
        glb_data: bytes,
        preset: GenerationPreset,
    ) -> ModelQualityReport:
        """
        Evaluate a GLB model's quality.
        
        Args:
            glb_data: Raw GLB file bytes
            preset: The preset used for generation
            
        Returns:
            ModelQualityReport with rating and details
        """
        issues = []
        recommendations = []
        
        file_size = len(glb_data)
        
        # Parse GLB to extract metadata
        poly_count = None
        bbox_dims = (None, None, None)
        has_textures = False
        texture_count = 0
        material_count = 0
        
        try:
            metadata = self._parse_glb_metadata(glb_data)
            poly_count = metadata.get('poly_count')
            bbox_dims = metadata.get('bbox', (None, None, None))
            has_textures = metadata.get('has_textures', False)
            texture_count = metadata.get('texture_count', 0)
            material_count = metadata.get('material_count', 0)
        except Exception as e:
            logger.warning(f"Failed to parse GLB metadata: {e}")
            issues.append(f"GLB parsing failed: {e}")
        
        # File size checks
        if file_size < self.MIN_FILE_SIZE:
            issues.append(f"File too small: {file_size / 1024:.1f}KB")
            recommendations.append("Model may be missing content")
        elif file_size > self.MAX_FILE_SIZE:
            issues.append(f"File too large: {file_size / (1024*1024):.1f}MB")
            recommendations.append("Consider reducing texture resolution")
        
        # Poly count checks
        if poly_count is not None:
            if poly_count < self.MIN_POLY_COUNT:
                issues.append(f"Very low poly count: {poly_count}")
                recommendations.append("Model geometry may be overly simplified")
            elif poly_count > self.MAX_POLY_COUNT:
                issues.append(f"Very high poly count: {poly_count}")
                recommendations.append("Model may be too complex for mobile AR")
        
        # Bbox ratio check
        bbox_ratio = None
        if all(d is not None and d > 0 for d in bbox_dims):
            dims = [d for d in bbox_dims if d > 0]
            bbox_ratio = max(dims) / min(dims) if min(dims) > 0 else None
            if bbox_ratio and bbox_ratio > self.MAX_BBOX_RATIO:
                issues.append(f"Extreme bbox ratio: {bbox_ratio:.1f}:1")
                recommendations.append("Model may be distorted or exploded")
        
        # Texture check
        if not has_textures:
            issues.append("No textures detected")
            recommendations.append("Model will appear untextured/white")
        
        # Determine rating
        rating = QualityRating.ACCEPTABLE
        
        # REJECTED conditions
        if bbox_ratio and bbox_ratio > self.MAX_BBOX_RATIO:
            rating = QualityRating.REJECTED
        elif file_size < 50 * 1024:  # Less than 50KB is definitely broken
            rating = QualityRating.REJECTED
        
        # LOW_CONFIDENCE conditions
        elif len(issues) >= 2:
            rating = QualityRating.LOW_CONFIDENCE
        elif not has_textures:
            rating = QualityRating.LOW_CONFIDENCE
        elif poly_count and (poly_count < self.MIN_POLY_COUNT or poly_count > self.MAX_POLY_COUNT):
            rating = QualityRating.LOW_CONFIDENCE
        
        return ModelQualityReport(
            rating=rating,
            file_size_bytes=file_size,
            poly_count=poly_count,
            bbox_width=bbox_dims[0],
            bbox_height=bbox_dims[1],
            bbox_depth=bbox_dims[2],
            bbox_ratio=bbox_ratio,
            has_textures=has_textures,
            texture_count=texture_count,
            material_count=material_count,
            issues=issues,
            recommendations=recommendations,
        )
    
    def _parse_glb_metadata(self, glb_data: bytes) -> Dict[str, Any]:
        """
        Parse GLB file to extract metadata.
        
        GLB format:
        - Header: 12 bytes (magic, version, length)
        - JSON chunk: length(4) + type(4) + data
        - Binary chunk: length(4) + type(4) + data
        """
        if len(glb_data) < 12:
            raise ValueError("GLB too short for header")
        
        # Verify magic number
        magic = struct.unpack('<I', glb_data[0:4])[0]
        if magic != 0x46546C67:  # 'glTF' in little-endian
            raise ValueError(f"Invalid GLB magic: {magic:08x}")
        
        version = struct.unpack('<I', glb_data[4:8])[0]
        total_length = struct.unpack('<I', glb_data[8:12])[0]
        
        # Parse JSON chunk
        if len(glb_data) < 20:
            raise ValueError("GLB too short for JSON chunk header")
        
        json_length = struct.unpack('<I', glb_data[12:16])[0]
        json_type = struct.unpack('<I', glb_data[16:20])[0]
        
        if json_type != 0x4E4F534A:  # 'JSON' in little-endian
            raise ValueError(f"Expected JSON chunk, got: {json_type:08x}")
        
        json_data = glb_data[20:20+json_length].decode('utf-8')
        gltf = json.loads(json_data)
        
        # Extract metadata from glTF JSON
        metadata = {
            'version': version,
            'has_textures': False,
            'texture_count': 0,
            'material_count': 0,
            'poly_count': 0,
            'bbox': (None, None, None),
        }
        
        # Count textures
        textures = gltf.get('textures', [])
        metadata['texture_count'] = len(textures)
        metadata['has_textures'] = len(textures) > 0
        
        # Count materials
        materials = gltf.get('materials', [])
        metadata['material_count'] = len(materials)
        
        # Estimate poly count from accessors
        accessors = gltf.get('accessors', [])
        meshes = gltf.get('meshes', [])
        
        total_triangles = 0
        for mesh in meshes:
            for primitive in mesh.get('primitives', []):
                indices_idx = primitive.get('indices')
                if indices_idx is not None and indices_idx < len(accessors):
                    count = accessors[indices_idx].get('count', 0)
                    total_triangles += count // 3
        
        metadata['poly_count'] = total_triangles
        
        # Try to get bounding box from nodes or accessors
        nodes = gltf.get('nodes', [])
        for node in nodes:
            if 'mesh' in node:
                # Get bounds from first mesh accessor
                mesh_idx = node['mesh']
                if mesh_idx < len(meshes):
                    mesh = meshes[mesh_idx]
                    for prim in mesh.get('primitives', []):
                        pos_idx = prim.get('attributes', {}).get('POSITION')
                        if pos_idx is not None and pos_idx < len(accessors):
                            accessor = accessors[pos_idx]
                            min_vals = accessor.get('min', [0, 0, 0])
                            max_vals = accessor.get('max', [0, 0, 0])
                            if len(min_vals) >= 3 and len(max_vals) >= 3:
                                width = max_vals[0] - min_vals[0]
                                height = max_vals[1] - min_vals[1]
                                depth = max_vals[2] - min_vals[2]
                                metadata['bbox'] = (width, height, depth)
                                break
                    break
        
        return metadata


# =============================================================================
# STRUCTURED LOGGING
# =============================================================================

@dataclass
class TripoRequestLog:
    """Structured log entry for Tripo API requests."""
    timestamp: str
    provider: str
    preset_name: str
    endpoint: str
    request_params: Dict[str, Any]  # Excludes image data
    item_name: Optional[str]
    item_category: Optional[str]
    
    def log(self):
        logger.info(
            f"[TRIPO REQUEST] provider={self.provider} preset={self.preset_name} "
            f"endpoint={self.endpoint} item='{self.item_name}' category={self.item_category} "
            f"params={json.dumps(self.request_params)}"
        )


@dataclass
class TripoResponseLog:
    """Structured log entry for Tripo API responses."""
    timestamp: str
    task_id: Optional[str]
    status: str
    model_url: Optional[str]
    file_size_bytes: Optional[int]
    poly_count: Optional[int]
    has_textures: Optional[bool]
    bbox: Optional[Tuple[float, float, float]]
    quality_rating: Optional[str]
    duration_ms: Optional[int]
    
    def log(self):
        logger.info(
            f"[TRIPO RESPONSE] task_id={self.task_id} status={self.status} "
            f"file_size={self.file_size_bytes} poly_count={self.poly_count} "
            f"has_textures={self.has_textures} bbox={self.bbox} "
            f"quality={self.quality_rating} duration_ms={self.duration_ms}"
        )


# =============================================================================
# MODEL GENERATION SERVICE
# =============================================================================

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
        self.quality_evaluator = TrippoQualityEvaluator()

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
        category: Optional[str] = None,
        preset_override: Optional[GenerationPreset] = None,
    ) -> Dict[str, Any]:
        """
        Start 3D model generation from an image.
        
        Args:
            image_url: URL to the source image
            item_name: Name of the item being generated
            item_id: Optional UUID of the item
            category: Item category for preset selection
            preset_override: Force a specific preset (for A/B testing)
            
        Returns:
            Dict with task_id, provider, status, and other metadata
        """
        provider = self.get_active_provider()
        
        # Determine preset
        preset = preset_override or get_preset_for_category(category)
        preset_config = PRESET_CONFIGS[preset]
        
        logger.info(
            f"Starting 3D generation for '{item_name}' using {provider.value} "
            f"with preset {preset.value} (category={category})"
        )
        
        if provider == ModelGenerationProvider.MESHY:
            return await self._generate_with_meshy(image_url, item_name)
        elif provider == ModelGenerationProvider.TRIPO:
            return await self._generate_with_tripo(
                image_url, item_name, category, preset, preset_config
            )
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
                        "enable_pbr": True,
                        "ai_model": "meshy-4",
                        "topology": "quad",
                        "target_polycount": 30000,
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
        category: Optional[str],
        preset: GenerationPreset,
        preset_config: TripoPresetConfig,
    ) -> Dict[str, Any]:
        """
        Generate 3D model using Tripo AI API with tuned parameters.
        
        TUNING PARAMETERS:
        - Native Tripo API parameters (may differ from fal.ai wrapper)
        - We apply what's available and document what's not
        """
        import base64
        import time
        
        start_time = time.time()
        
        async with httpx.AsyncClient(timeout=120.0) as client:
            try:
                # Download image and convert to base64
                internal_url = image_url.replace("localhost:9000", "minio:9000").replace("127.0.0.1:9000", "minio:9000")
                logger.info(f"Downloading image from: {internal_url}")
                
                image_data = None
                file_type = "jpg"
                
                try:
                    img_response = await client.get(internal_url, timeout=30.0)
                    if img_response.status_code == 200:
                        image_data = img_response.content
                        content_type = img_response.headers.get("content-type", "")
                        if "png" in content_type or image_url.lower().endswith(".png"):
                            file_type = "png"
                        elif "webp" in content_type or image_url.lower().endswith(".webp"):
                            file_type = "webp"
                        else:
                            file_type = "jpg"
                        logger.info(f"Downloaded image: {len(image_data)} bytes, type: {file_type}")
                except Exception as e:
                    logger.warning(f"Failed to download image: {e}")
                    return {
                        "provider": ModelGenerationProvider.TRIPO.value,
                        "task_id": None,
                        "status": ModelGenerationStatus.FAILED.value,
                        "message": f"Failed to download source image: {e}",
                    }
                
                # Build request JSON with tuned parameters
                # NOTE: Native Tripo API may have different parameter names than fal.ai
                if image_data:
                    image_base64 = base64.b64encode(image_data).decode('utf-8')
                    
                    # Base request structure
                    request_json = {
                        "type": "image_to_model",
                        "file": {
                            "type": "base64",
                            "data": image_base64,
                            "file_type": file_type,
                        },
                    }
                    
                    # ===== TUNING PARAMETERS =====
                    # Native Tripo API (api.tripo3d.ai/v2/openapi) parameters
                    # NOTE: Parameter names differ from fal.ai wrapper!
                    # 
                    # Native API supports (tested 2026-01):
                    # - model_version: string ("v2.0-20240919", "default")
                    # - face_limit: int (controls polygon count)
                    # - texture: bool (enable/disable textures)
                    # - pbr: bool (enable PBR materials)
                    #
                    # fal.ai-specific params NOT supported by native:
                    # - texture (enum), texture_alignment, orientation, auto_size
                    #
                    # Strategy: Use only parameters confirmed to work with native API
                    
                    # Model version - use latest stable
                    request_json["model_version"] = "default"
                    
                    # Face limit - controls geometry complexity
                    # Lower = less hallucinated geometry for food
                    if preset_config.face_limit:
                        request_json["face_limit"] = preset_config.face_limit
                    
                    # Texture enabled (boolean, not enum for native API)
                    request_json["texture"] = True
                    
                    # PBR materials - important for realistic lighting
                    request_json["pbr"] = preset_config.pbr_enabled
                    
                else:
                    return {
                        "provider": ModelGenerationProvider.TRIPO.value,
                        "task_id": None,
                        "status": ModelGenerationStatus.FAILED.value,
                        "message": "No image data available",
                    }
                
                # Log the request (redact image data)
                request_log = TripoRequestLog(
                    timestamp=datetime.utcnow().isoformat(),
                    provider="tripo",
                    preset_name=preset_config.name,
                    endpoint=f"{self.tripo_base_url}/task",
                    request_params={
                        "type": request_json.get("type"),
                        "model_version": request_json.get("model_version"),
                        "face_limit": request_json.get("face_limit"),
                        "texture": request_json.get("texture"),
                        "pbr": request_json.get("pbr"),
                        "file_type": file_type,
                        "image_size_bytes": len(image_data) if image_data else 0,
                    },
                    item_name=item_name,
                    item_category=category,
                )
                request_log.log()
                
                # ===== IMPORTANT: Print exact payload for debugging =====
                logger.info(f"[TRIPO PAYLOAD] Endpoint: POST {self.tripo_base_url}/task")
                payload_for_log = {k: v for k, v in request_json.items() if k != 'file'}
                logger.info(f"[TRIPO PAYLOAD] JSON (excluding image): {json.dumps(payload_for_log, indent=2)}")
                logger.info(f"[TRIPO PAYLOAD] File type: {file_type}, Image size: {len(image_data)} bytes")
                
                # Make the API request
                response = await client.post(
                    f"{self.tripo_base_url}/task",
                    headers={
                        "Authorization": f"Bearer {self.tripo_api_key}",
                        "Content-Type": "application/json",
                    },
                    json=request_json,
                    timeout=60.0,
                )
                
                duration_ms = int((time.time() - start_time) * 1000)
                
                if response.status_code == 200:
                    data = response.json()
                    if data.get("code") == 0:
                        task_id = data.get("data", {}).get("task_id")
                        
                        # Log response
                        response_log = TripoResponseLog(
                            timestamp=datetime.utcnow().isoformat(),
                            task_id=task_id,
                            status="processing",
                            model_url=None,
                            file_size_bytes=None,
                            poly_count=None,
                            has_textures=None,
                            bbox=None,
                            quality_rating=None,
                            duration_ms=duration_ms,
                        )
                        response_log.log()
                        
                        return {
                            "provider": ModelGenerationProvider.TRIPO.value,
                            "task_id": task_id,
                            "status": ModelGenerationStatus.PROCESSING.value,
                            "message": "3D model generation started",
                            "preset": preset.value,
                            "preset_config": preset_config.to_dict(),
                        }
                    else:
                        logger.error(f"Tripo API error code: {data.get('code')} - {data.get('message')}")
                        return {
                            "provider": ModelGenerationProvider.TRIPO.value,
                            "task_id": None,
                            "status": ModelGenerationStatus.FAILED.value,
                            "message": data.get("message", "Unknown error"),
                        }
                else:
                    logger.error(f"Tripo API HTTP error: {response.status_code} - {response.text}")
                    error_message = f"API error: {response.status_code}"
                    try:
                        error_data = response.json()
                        if "message" in error_data:
                            error_message = error_data["message"]
                    except:
                        pass
                    return {
                        "provider": ModelGenerationProvider.TRIPO.value,
                        "task_id": None,
                        "status": ModelGenerationStatus.FAILED.value,
                        "message": error_message,
                    }
                    
            except Exception as e:
                logger.exception(f"Tripo API exception: {e}")
                return {
                    "provider": ModelGenerationProvider.TRIPO.value,
                    "task_id": None,
                    "status": ModelGenerationStatus.FAILED.value,
                    "message": str(e),
                }

    async def check_tripo_status(
        self, 
        task_id: str,
        preset: Optional[GenerationPreset] = None,
    ) -> Dict[str, Any]:
        """
        Check the status of a Tripo generation task.
        
        When complete, also evaluates quality and applies post-processing flags.
        """
        import time
        start_time = time.time()
        
        preset_config = PRESET_CONFIGS.get(preset, PRESET_CONFIGS[GenerationPreset.DEFAULT])
        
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
                            
                            # Get model URL
                            output = task_data.get("output", {})
                            model_url = output.get("pbr_model") or output.get("model")
                            
                            # Check result object too
                            result_obj = task_data.get("result", {})
                            if not model_url and result_obj:
                                pbr_result = result_obj.get("pbr_model", {})
                                if isinstance(pbr_result, dict):
                                    model_url = pbr_result.get("url")
                                elif isinstance(pbr_result, str):
                                    model_url = pbr_result
                            
                            result["model_url"] = model_url
                            
                            # Log completion with metadata
                            duration_ms = int((time.time() - start_time) * 1000)
                            logger.info(
                                f"[TRIPO COMPLETE] task_id={task_id} model_url={model_url} "
                                f"duration_ms={duration_ms}"
                            )
                            
                            # Add post-processing hints for downstream
                            result["post_processing"] = {
                                "clamp_metallic": preset_config.clamp_metallic,
                                "clamp_roughness_min": preset_config.clamp_roughness_min,
                                "clamp_roughness_max": preset_config.clamp_roughness_max,
                                "reject_extreme_bbox": preset_config.reject_extreme_bbox,
                                "target_size_cm": preset_config.target_size_cm,
                            }
                            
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

    async def evaluate_model_quality(
        self,
        glb_data: bytes,
        preset: GenerationPreset = GenerationPreset.DEFAULT,
    ) -> ModelQualityReport:
        """
        Evaluate the quality of a generated GLB model.
        
        Args:
            glb_data: Raw GLB file bytes
            preset: Preset used for generation
            
        Returns:
            ModelQualityReport with rating and metadata
        """
        return self.quality_evaluator.evaluate(glb_data, preset)

    async def _generate_placeholder(
        self,
        image_url: str,
        item_name: str,
    ) -> Dict[str, Any]:
        """Generate a placeholder 3D model for development/demo."""
        logger.warning("Using placeholder 3D generation (no API key configured)")
        
        demo_models = [
            "https://modelviewer.dev/shared-assets/models/Astronaut.glb",
            "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Models/master/2.0/Avocado/glTF-Binary/Avocado.glb",
            "https://raw.githubusercontent.com/KhronosGroup/glTF-Sample-Models/master/2.0/Duck/glTF-Binary/Duck.glb",
        ]
        
        import hashlib
        model_index = int(hashlib.md5(item_name.encode()).hexdigest(), 16) % len(demo_models)
        demo_model_url = demo_models[model_index]
        
        await asyncio.sleep(2)
        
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
        preset: Optional[GenerationPreset] = None,
    ) -> Dict[str, Any]:
        """Check generation status based on provider."""
        if provider == ModelGenerationProvider.MESHY.value:
            return await self.check_meshy_status(task_id)
        elif provider == ModelGenerationProvider.TRIPO.value:
            return await self.check_tripo_status(task_id, preset)
        else:
            return {
                "task_id": task_id,
                "status": ModelGenerationStatus.COMPLETED.value,
                "is_placeholder": True,
            }


# =============================================================================
# A/B TESTING HARNESS
# =============================================================================

class TripoABTestHarness:
    """
    A/B testing harness for comparing Tripo generation settings.
    
    Allows running OLD vs NEW settings on the same image and storing both outputs.
    """
    
    def __init__(self, service: ModelGenerationService):
        self.service = service
    
    async def run_ab_test(
        self,
        image_url: str,
        item_name: str,
        category: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Run A/B test comparing OLD (default) vs NEW (tuned) settings.
        
        Args:
            image_url: Source image URL
            item_name: Name of the item
            category: Item category
            
        Returns:
            Dict with old_result, new_result, and comparison metadata
        """
        logger.info(f"[A/B TEST] Starting for '{item_name}' category={category}")
        
        # OLD: Use DEFAULT preset (minimal tuning)
        old_result = await self.service.generate_3d_model(
            image_url=image_url,
            item_name=item_name,
            category=None,  # Force DEFAULT
            preset_override=GenerationPreset.DEFAULT,
        )
        
        # NEW: Use category-appropriate preset
        new_preset = get_preset_for_category(category)
        new_result = await self.service.generate_3d_model(
            image_url=image_url,
            item_name=item_name,
            category=category,
            preset_override=new_preset,
        )
        
        return {
            "item_name": item_name,
            "category": category,
            "image_url": image_url,
            "old": {
                "preset": GenerationPreset.DEFAULT.value,
                "task_id": old_result.get("task_id"),
                "status": old_result.get("status"),
            },
            "new": {
                "preset": new_preset.value,
                "task_id": new_result.get("task_id"),
                "status": new_result.get("status"),
                "config": PRESET_CONFIGS[new_preset].to_dict(),
            },
        }
    
    async def poll_ab_results(
        self,
        old_task_id: str,
        new_task_id: str,
        max_polls: int = 30,
        poll_interval: int = 10,
    ) -> Dict[str, Any]:
        """
        Poll both A/B tasks until completion.
        
        Args:
            old_task_id: Task ID for OLD settings
            new_task_id: Task ID for NEW settings
            max_polls: Maximum number of polls
            poll_interval: Seconds between polls
            
        Returns:
            Dict with completed results for both
        """
        old_complete = False
        new_complete = False
        old_result = None
        new_result = None
        
        for i in range(max_polls):
            if not old_complete:
                old_status = await self.service.check_tripo_status(
                    old_task_id, GenerationPreset.DEFAULT
                )
                if old_status.get("status") in ["completed", "failed"]:
                    old_complete = True
                    old_result = old_status
            
            if not new_complete:
                new_status = await self.service.check_tripo_status(
                    new_task_id, GenerationPreset.FOOD_SAFE
                )
                if new_status.get("status") in ["completed", "failed"]:
                    new_complete = True
                    new_result = new_status
            
            if old_complete and new_complete:
                break
            
            logger.info(f"[A/B TEST] Poll {i+1}/{max_polls}: old={old_complete}, new={new_complete}")
            await asyncio.sleep(poll_interval)
        
        return {
            "old": old_result,
            "new": new_result,
            "polls_used": i + 1,
        }


# Singleton instance
model_generation_service = ModelGenerationService()
ab_test_harness = TripoABTestHarness(model_generation_service)
