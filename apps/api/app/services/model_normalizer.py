"""Model Normalizer Service for AR framing.

Extracts bounding box from GLB files and computes:
- Scale factor based on category
- Camera orbit and framing hints
- AR placement settings

CRITICAL: This ensures models never appear too large or overlap in AR.
"""
import logging
import tempfile
import os
from typing import Optional, Dict, Any
from uuid import UUID

import trimesh
import numpy as np

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.model_asset import ModelAsset
from app.models.item import Item
from app.core.s3 import s3_client

logger = logging.getLogger(__name__)


class ModelNormalizer:
    """Service for normalizing 3D models for consistent AR display."""
    
    # Category-based target sizes in meters (diameter/width)
    CATEGORY_TARGET_SIZES = {
        # Food items
        "burger": 0.12,       # 12cm
        "sandwich": 0.15,     # 15cm
        "pizza": 0.30,        # 30cm
        "biryani": 0.25,      # 25cm plate
        "rice": 0.22,         # 22cm
        "pulao": 0.25,        # 25cm
        "curry": 0.20,        # 20cm bowl
        "karahi": 0.25,       # 25cm
        "drink": 0.08,        # 8cm glass
        "beverage": 0.10,     # 10cm
        "dessert": 0.12,      # 12cm
        "appetizer": 0.15,    # 15cm
        "soup": 0.15,         # 15cm bowl
        "salad": 0.20,        # 20cm
        "steak": 0.25,        # 25cm plate
        "pasta": 0.22,        # 22cm
        "noodles": 0.22,      # 22cm
        "kebab": 0.20,        # 20cm
        "tikka": 0.18,        # 18cm
        "chicken": 0.22,      # 22cm
        "mutton": 0.22,       # 22cm
        "beef": 0.22,         # 22cm
        "fish": 0.22,         # 22cm
        "seafood": 0.20,      # 20cm
        "bread": 0.15,        # 15cm
        "naan": 0.20,         # 20cm
        "roti": 0.18,         # 18cm
        "cake": 0.15,         # 15cm
        "ice cream": 0.10,    # 10cm
        "coffee": 0.08,       # 8cm
        "tea": 0.08,          # 8cm
        "juice": 0.10,        # 10cm
        # Default
        "default": 0.20,      # 20cm fallback
    }
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    @classmethod
    def get_target_size(cls, category: str | None, item_name: str | None = None) -> float:
        """Get target size in meters for a category/item.
        
        Checks both category and item name for matches.
        """
        search_text = f"{category or ''} {item_name or ''}".lower()
        
        # Check for matches in order of specificity
        for key, size in cls.CATEGORY_TARGET_SIZES.items():
            if key in search_text:
                return size
        
        return cls.CATEGORY_TARGET_SIZES["default"]
    
    async def normalize_model(
        self,
        model_asset_id: UUID,
        item_id: UUID,
    ) -> Dict[str, Any]:
        """Normalize a model and store metadata.
        
        1. Download GLB from S3
        2. Load with trimesh
        3. Compute bounding box
        4. Calculate scale factor based on category
        5. Compute camera framing
        6. Update model_assets record
        
        Returns normalization results.
        """
        # Get model asset
        result = await self.session.execute(
            select(ModelAsset).where(ModelAsset.id == model_asset_id)
        )
        model_asset = result.scalar_one_or_none()
        
        if not model_asset or not model_asset.url:
            logger.error(f"Model asset {model_asset_id} not found or has no URL")
            return {"success": False, "error": "Model asset not found"}
        
        # Get item for category info
        result = await self.session.execute(
            select(Item).where(Item.id == item_id)
        )
        item = result.scalar_one_or_none()
        
        try:
            # Download GLB to temp file
            glb_data = await self._download_model(model_asset.s3_key or model_asset.url)
            if not glb_data:
                return {"success": False, "error": "Failed to download model"}
            
            # Parse with trimesh
            bbox, mesh_info = self._extract_bbox(glb_data)
            if not bbox:
                return {"success": False, "error": "Failed to extract bounding box"}
            
            # Get target size based on category and item name
            target_size = self.get_target_size(
                item.category if item else None,
                item.name if item else None
            )
            
            # Calculate scale factor
            max_dim = max(bbox["width"], bbox["height"], bbox["depth"])
            if max_dim > 0:
                scale_factor = target_size / max_dim
            else:
                scale_factor = 1.0
            
            # Compute camera framing
            camera_settings = self._compute_camera_framing(bbox, scale_factor)
            
            # Compute quality score
            quality_score, quality_flags = self._compute_quality(bbox, mesh_info)
            
            # Update model asset
            await self.session.execute(
                update(ModelAsset)
                .where(ModelAsset.id == model_asset_id)
                .values(
                    bbox_width=bbox["width"],
                    bbox_height=bbox["height"],
                    bbox_depth=bbox["depth"],
                    scale_factor=scale_factor,
                    pivot_offset={"x": 0, "y": 0, "z": 0},  # Assuming centered
                    camera_orbit=camera_settings["camera_orbit"],
                    camera_target=camera_settings["camera_target"],
                    field_of_view=camera_settings["field_of_view"],
                    ar_scale="fixed",
                    ar_placement="floor",
                    quality_score=quality_score,
                    quality_flags=quality_flags,
                    poly_count=mesh_info.get("poly_count"),
                    has_pbr_textures=mesh_info.get("has_textures", False),
                )
            )
            await self.session.commit()
            
            logger.info(
                f"Normalized model {model_asset_id}: "
                f"bbox={bbox['width']:.3f}x{bbox['height']:.3f}x{bbox['depth']:.3f}m, "
                f"scale={scale_factor:.3f}, quality={quality_score}"
            )
            
            return {
                "success": True,
                "bbox": bbox,
                "scale_factor": scale_factor,
                "target_size": target_size,
                "camera_settings": camera_settings,
                "quality_score": quality_score,
            }
            
        except Exception as e:
            logger.exception(f"Error normalizing model {model_asset_id}: {e}")
            return {"success": False, "error": str(e)}
    
    async def _download_model(self, url_or_key: str) -> Optional[bytes]:
        """Download model from S3 or URL."""
        try:
            if url_or_key.startswith("http"):
                # Download from URL
                import httpx
                async with httpx.AsyncClient(timeout=60.0) as client:
                    response = await client.get(url_or_key)
                    if response.status_code == 200:
                        return response.content
            else:
                # Download from S3 key
                return await s3_client.download_file(url_or_key)
        except Exception as e:
            logger.error(f"Error downloading model: {e}")
        return None
    
    def _extract_bbox(self, glb_data: bytes) -> tuple[Optional[Dict], Dict]:
        """Extract bounding box from GLB data.
        
        Returns (bbox_dict, mesh_info_dict)
        """
        mesh_info = {
            "poly_count": 0,
            "has_textures": False,
            "vertex_count": 0,
        }
        
        try:
            # Save to temp file for trimesh
            with tempfile.NamedTemporaryFile(suffix=".glb", delete=False) as f:
                f.write(glb_data)
                temp_path = f.name
            
            try:
                # Load with trimesh
                scene = trimesh.load(temp_path, force="scene")
                
                if isinstance(scene, trimesh.Scene):
                    # Get combined bounds
                    bounds = scene.bounds
                    
                    # Count geometry
                    for name, geom in scene.geometry.items():
                        if hasattr(geom, "faces"):
                            mesh_info["poly_count"] += len(geom.faces)
                        if hasattr(geom, "vertices"):
                            mesh_info["vertex_count"] += len(geom.vertices)
                        if hasattr(geom, "visual") and geom.visual is not None:
                            if hasattr(geom.visual, "material") and geom.visual.material is not None:
                                mesh_info["has_textures"] = True
                    
                elif isinstance(scene, trimesh.Trimesh):
                    bounds = scene.bounds
                    mesh_info["poly_count"] = len(scene.faces)
                    mesh_info["vertex_count"] = len(scene.vertices)
                    if hasattr(scene, "visual") and scene.visual is not None:
                        mesh_info["has_textures"] = True
                else:
                    logger.warning(f"Unknown trimesh type: {type(scene)}")
                    return None, mesh_info
                
                if bounds is None or len(bounds) != 2:
                    return None, mesh_info
                
                # Calculate dimensions
                min_point, max_point = bounds
                dimensions = max_point - min_point
                
                bbox = {
                    "width": float(dimensions[0]),
                    "height": float(dimensions[1]),
                    "depth": float(dimensions[2]),
                    "min": [float(x) for x in min_point],
                    "max": [float(x) for x in max_point],
                }
                
                return bbox, mesh_info
                
            finally:
                # Clean up temp file
                os.unlink(temp_path)
                
        except Exception as e:
            logger.error(f"Error extracting bbox: {e}")
            return None, mesh_info
    
    def _compute_camera_framing(self, bbox: Dict, scale_factor: float) -> Dict[str, str]:
        """Compute optimal camera framing for the model.
        
        Returns camera_orbit, camera_target, field_of_view settings.
        """
        # After scaling, the model should be around target_size
        # We want the camera to frame the model nicely
        
        # Scaled dimensions
        scaled_width = bbox["width"] * scale_factor
        scaled_height = bbox["height"] * scale_factor
        scaled_depth = bbox["depth"] * scale_factor
        max_scaled = max(scaled_width, scaled_height, scaled_depth)
        
        # Camera distance should be about 2-3x the model size for good framing
        # For AR, we want it closer
        camera_distance = max_scaled * 2.5
        
        # Camera orbit: theta (horizontal), phi (vertical), radius
        # Default: front view, slightly above (75 degrees from top = 15 deg above horizontal)
        camera_orbit = f"0deg 75deg {camera_distance:.3f}m"
        
        # Camera target: center of the model
        camera_target = "auto auto auto"
        
        # Field of view: narrower for small objects, wider for large
        if max_scaled < 0.1:
            fov = "25deg"
        elif max_scaled < 0.2:
            fov = "30deg"
        else:
            fov = "35deg"
        
        return {
            "camera_orbit": camera_orbit,
            "camera_target": camera_target,
            "field_of_view": fov,
            "camera_distance": camera_distance,
        }
    
    def _compute_quality(self, bbox: Dict, mesh_info: Dict) -> tuple[int, list]:
        """Compute quality score and flags for the model.
        
        Returns (score 0-100, list of quality flags)
        """
        score = 70  # Base score
        flags = []
        
        # Check for extreme aspect ratios (might indicate bad generation)
        width, height, depth = bbox["width"], bbox["height"], bbox["depth"]
        dims = [width, height, depth]
        max_dim = max(dims)
        min_dim = min(d for d in dims if d > 0.001)
        
        if max_dim > 0 and min_dim > 0:
            aspect_ratio = max_dim / min_dim
            if aspect_ratio > 10:
                score -= 20
                flags.append("extreme_aspect_ratio")
            elif aspect_ratio > 5:
                score -= 10
                flags.append("high_aspect_ratio")
        
        # Check poly count
        poly_count = mesh_info.get("poly_count", 0)
        if poly_count < 100:
            score -= 15
            flags.append("low_poly_count")
        elif poly_count > 100000:
            score -= 10
            flags.append("high_poly_count")
        
        # Bonus for textures
        if mesh_info.get("has_textures"):
            score += 10
        else:
            flags.append("no_textures")
        
        # Check for very small or very large raw dimensions
        if max_dim < 0.01:  # < 1cm
            score -= 15
            flags.append("very_small")
        elif max_dim > 10:  # > 10m
            score -= 15
            flags.append("very_large")
        
        # Clamp score
        score = max(0, min(100, score))
        
        return score, flags


# Helper function for use in other services
async def normalize_model_asset(
    session: AsyncSession,
    model_asset_id: UUID,
    item_id: UUID,
) -> Dict[str, Any]:
    """Convenience function to normalize a model asset."""
    normalizer = ModelNormalizer(session)
    return await normalizer.normalize_model(model_asset_id, item_id)
