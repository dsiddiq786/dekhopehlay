"""
Development and Testing Routes

IMPORTANT: These routes should be disabled in production!
They expose internal testing functionality for Tripo tuning.
"""

from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query, HTTPException, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from pydantic import BaseModel
import logging
import asyncio

from app.core.database import get_db
from app.core.config import settings
from app.models.item import Item
from app.services.model_generation import (
    model_generation_service,
    ab_test_harness,
    GenerationPreset,
    PRESET_CONFIGS,
    get_preset_for_category,
    TrippoQualityEvaluator,
)

logger = logging.getLogger(__name__)

router = APIRouter()


# =============================================================================
# SCHEMAS
# =============================================================================

class ABTestRequest(BaseModel):
    """Request to run A/B test on an item."""
    item_id: UUID
    
class ABTestBatchRequest(BaseModel):
    """Request to run A/B tests on multiple items."""
    item_ids: List[UUID]

class RegenerateWithPresetRequest(BaseModel):
    """Request to regenerate item with specific preset."""
    item_id: UUID
    preset: str  # "food_safe", "drink_safe", "default", etc.

class PresetInfo(BaseModel):
    """Preset configuration info."""
    name: str
    face_limit: Optional[int]
    texture_quality: str
    texture_alignment: str
    pbr_enabled: bool
    orientation: str
    clamp_metallic: bool
    clamp_roughness_min: float
    clamp_roughness_max: float

class ABTestResult(BaseModel):
    """Result of an A/B test."""
    item_id: UUID
    item_name: str
    category: Optional[str]
    old_task_id: Optional[str]
    new_task_id: Optional[str]
    old_preset: str
    new_preset: str
    status: str

class TripoPayloadInfo(BaseModel):
    """Current Tripo payload configuration."""
    endpoint: str
    parameters: dict
    preset_name: str
    category: Optional[str]


# =============================================================================
# ROUTES
# =============================================================================

@router.get("/presets")
async def list_presets():
    """List all available generation presets and their configurations."""
    presets = {}
    for preset in GenerationPreset:
        config = PRESET_CONFIGS[preset]
        presets[preset.value] = {
            "name": config.name,
            "face_limit": config.face_limit,
            "texture_quality": config.texture_quality,
            "texture_alignment": config.texture_alignment,
            "pbr_enabled": config.pbr_enabled,
            "orientation": config.orientation,
            "auto_size": config.auto_size,
            "clamp_metallic": config.clamp_metallic,
            "clamp_roughness_min": config.clamp_roughness_min,
            "clamp_roughness_max": config.clamp_roughness_max,
            "target_size_cm": config.target_size_cm,
        }
    return {
        "presets": presets,
        "category_map": {
            "food": "food_safe",
            "burger": "food_safe", 
            "pizza": "food_safe",
            "biryani": "food_safe",
            "drink": "drink_safe",
            "beverage": "drink_safe",
            "package": "package_safe",
            "default": "default",
        }
    }


@router.get("/tripo-payload")
async def get_current_tripo_payload(
    category: Optional[str] = Query(None, description="Item category to check"),
):
    """
    Show the EXACT Tripo request payload that would be sent for a given category.
    
    This is for debugging - shows what parameters we send to Tripo.
    NOTE: Native Tripo API has limited parameter support.
    """
    preset = get_preset_for_category(category)
    config = PRESET_CONFIGS[preset]
    
    # Build the payload (same as in model_generation.py)
    # Only includes parameters supported by native Tripo API
    payload = {
        "type": "image_to_model",
        "file": {
            "type": "base64",
            "data": "<BASE64_IMAGE_DATA_REDACTED>",
            "file_type": "jpg",
        },
        "model_version": "default",
        "texture": True,
        "pbr": config.pbr_enabled,
    }
    
    # Add face_limit if specified
    if config.face_limit:
        payload["face_limit"] = config.face_limit
    
    return {
        "endpoint": "POST https://api.tripo3d.ai/v2/openapi/task",
        "payload": payload,
        "preset_name": preset.value,
        "preset_config": config.to_dict(),
        "category_input": category,
        "note": "This is the TUNED payload for native Tripo API. Post-processing handles material fixes."
    }


@router.get("/tripo-payload/compare")
async def compare_old_vs_new_payload(
    category: str = Query("food", description="Item category"),
):
    """
    Compare OLD (default) vs NEW (tuned) Tripo payloads side-by-side.
    
    NOTE: Native Tripo API (api.tripo3d.ai) supports limited parameters.
    The fal.ai wrapper has more options but we use the native API.
    """
    old_config = PRESET_CONFIGS[GenerationPreset.DEFAULT]
    new_preset = get_preset_for_category(category)
    new_config = PRESET_CONFIGS[new_preset]
    
    old_payload = {
        "type": "image_to_model",
        "file": {"type": "base64", "data": "<REDACTED>", "file_type": "jpg"},
        # OLD: No other parameters! This was the problem.
    }
    
    # Native Tripo API parameters (confirmed working)
    new_payload = {
        "type": "image_to_model",
        "file": {"type": "base64", "data": "<REDACTED>", "file_type": "jpg"},
        "model_version": "default",
        "face_limit": new_config.face_limit,
        "texture": True,
        "pbr": new_config.pbr_enabled,
    }
    
    return {
        "category": category,
        "old": {
            "preset": "DEFAULT (no tuning)",
            "payload": old_payload,
            "issues": [
                "No face_limit - geometry can explode",
                "No model_version - may use unstable version",
                "No pbr - lighting may be off",
                "Tripo defaults may not be optimal for food",
            ]
        },
        "new": {
            "preset": new_preset.value,
            "payload": new_payload,
            "improvements": [
                f"face_limit={new_config.face_limit} - controlled geometry",
                "model_version=default - uses stable version",
                f"pbr={new_config.pbr_enabled} - proper lighting",
                "texture=True - ensures textures generated",
            ],
            "note": "Native Tripo API has limited tuning options. Post-processing is critical."
        },
        "post_processing": {
            "clamp_metallic": new_config.clamp_metallic,
            "clamp_roughness": f"{new_config.clamp_roughness_min}-{new_config.clamp_roughness_max}",
            "reject_extreme_bbox": new_config.reject_extreme_bbox,
            "note": "Applied after GLB download to fix material issues"
        },
        "api_limitations": {
            "native_api": "api.tripo3d.ai/v2/openapi",
            "supported_params": ["type", "file", "model_version", "face_limit", "texture", "pbr"],
            "fal_ai_only": ["texture_alignment", "orientation", "auto_size", "texture (enum)"],
            "conclusion": "Native API tuning is LIMITED. Post-processing and quality gating are essential."
        }
    }


@router.post("/ab-test/single")
async def run_ab_test_single(
    request: ABTestRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Run A/B test on a single item.
    
    Creates TWO 3D generation tasks:
    - OLD: Using DEFAULT preset (minimal parameters)
    - NEW: Using category-appropriate preset (FOOD_SAFE, etc.)
    
    Returns task IDs to poll for results.
    """
    # Get item
    result = await db.execute(
        select(Item).where(Item.id == request.item_id)
    )
    item = result.scalar_one_or_none()
    
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    
    if not item.poster_url:
        raise HTTPException(status_code=400, detail="Item has no poster image")
    
    # Run A/B test
    logger.info(f"[A/B TEST] Starting for item '{item.name}' (id={item.id})")
    
    ab_result = await ab_test_harness.run_ab_test(
        image_url=item.poster_url,
        item_name=item.name,
        category=item.category,
    )
    
    return {
        "item_id": str(item.id),
        "item_name": item.name,
        "category": item.category,
        "old": ab_result["old"],
        "new": ab_result["new"],
        "instructions": "Poll /dev/ab-test/status with both task IDs to get results"
    }


@router.get("/ab-test/status")
async def check_ab_test_status(
    old_task_id: str = Query(..., description="Task ID for OLD settings"),
    new_task_id: str = Query(..., description="Task ID for NEW settings"),
):
    """
    Check status of both A/B test tasks.
    
    Returns status and model URLs when complete.
    """
    old_status = await model_generation_service.check_tripo_status(
        old_task_id, GenerationPreset.DEFAULT
    )
    new_status = await model_generation_service.check_tripo_status(
        new_task_id, GenerationPreset.FOOD_SAFE
    )
    
    return {
        "old": {
            "task_id": old_task_id,
            "status": old_status.get("status"),
            "progress": old_status.get("progress"),
            "model_url": old_status.get("model_url"),
        },
        "new": {
            "task_id": new_task_id,
            "status": new_status.get("status"),
            "progress": new_status.get("progress"),
            "model_url": new_status.get("model_url"),
        },
        "comparison_ready": (
            old_status.get("status") == "completed" and 
            new_status.get("status") == "completed"
        )
    }


@router.post("/ab-test/batch")
async def run_ab_test_batch(
    request: ABTestBatchRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Run A/B tests on multiple items (batch).
    
    Returns immediately with task IDs.
    """
    results = []
    
    for item_id in request.item_ids:
        result = await db.execute(
            select(Item).where(Item.id == item_id)
        )
        item = result.scalar_one_or_none()
        
        if not item or not item.poster_url:
            results.append({
                "item_id": str(item_id),
                "error": "Item not found or no poster",
            })
            continue
        
        ab_result = await ab_test_harness.run_ab_test(
            image_url=item.poster_url,
            item_name=item.name,
            category=item.category,
        )
        
        results.append({
            "item_id": str(item.id),
            "item_name": item.name,
            "category": item.category,
            "old_task_id": ab_result["old"]["task_id"],
            "new_task_id": ab_result["new"]["task_id"],
        })
    
    return {
        "tests": results,
        "total": len(results),
        "instructions": "Use /dev/ab-test/status to check each pair"
    }


@router.post("/regenerate-with-preset")
async def regenerate_with_specific_preset(
    request: RegenerateWithPresetRequest,
    db: AsyncSession = Depends(get_db),
):
    """
    Regenerate an item's 3D model with a specific preset.
    
    Useful for testing different presets on the same image.
    """
    # Get item
    result = await db.execute(
        select(Item).where(Item.id == request.item_id)
    )
    item = result.scalar_one_or_none()
    
    if not item:
        raise HTTPException(status_code=404, detail="Item not found")
    
    if not item.poster_url:
        raise HTTPException(status_code=400, detail="Item has no poster image")
    
    # Parse preset
    try:
        preset = GenerationPreset(request.preset)
    except ValueError:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid preset: {request.preset}. Valid: {[p.value for p in GenerationPreset]}"
        )
    
    # Generate with specific preset
    gen_result = await model_generation_service.generate_3d_model(
        image_url=item.poster_url,
        item_name=item.name,
        item_id=item.id,
        category=item.category,
        preset_override=preset,
    )
    
    return {
        "item_id": str(item.id),
        "item_name": item.name,
        "preset_used": preset.value,
        "task_id": gen_result.get("task_id"),
        "status": gen_result.get("status"),
        "preset_config": PRESET_CONFIGS[preset].to_dict(),
    }


@router.get("/items/food")
async def list_food_items(
    limit: int = Query(10, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
):
    """
    List food items that can be used for A/B testing.
    
    Returns items with poster_url (required for 3D generation).
    """
    result = await db.execute(
        select(Item)
        .where(Item.poster_url.isnot(None))
        .where(Item.is_active == True)
        .order_by(Item.created_at.desc())
        .limit(limit)
    )
    items = result.scalars().all()
    
    return {
        "items": [
            {
                "id": str(item.id),
                "name": item.name,
                "category": item.category,
                "poster_url": item.poster_url,
                "model_url": item.model_url,
                "suggested_preset": get_preset_for_category(item.category).value,
            }
            for item in items
        ],
        "total": len(items),
    }


@router.get("/quality/evaluate")
async def evaluate_model_quality(
    model_url: str = Query(..., description="URL to GLB model"),
):
    """
    Evaluate quality of an existing GLB model.
    
    Downloads the model and runs quality heuristics.
    """
    import httpx
    
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(model_url)
            if response.status_code != 200:
                raise HTTPException(
                    status_code=400, 
                    detail=f"Failed to download model: HTTP {response.status_code}"
                )
            
            glb_data = response.content
            
            evaluator = TrippoQualityEvaluator()
            report = evaluator.evaluate(glb_data, GenerationPreset.FOOD_SAFE)
            
            return {
                "model_url": model_url,
                "quality_report": report.to_dict(),
            }
            
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/comparison-viewer")
async def get_comparison_viewer_html(
    old_url: str = Query(..., description="URL to OLD model GLB"),
    new_url: str = Query(..., description="URL to NEW model GLB"),
    item_name: str = Query("Item", description="Item name for display"),
):
    """
    Returns HTML page for side-by-side model comparison.
    
    Open in browser to visually compare OLD vs NEW.
    """
    html = f"""
<!DOCTYPE html>
<html>
<head>
    <title>A/B Model Comparison: {item_name}</title>
    <script type="module" src="https://ajax.googleapis.com/ajax/libs/model-viewer/3.3.0/model-viewer.min.js"></script>
    <style>
        body {{ 
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            margin: 0; 
            padding: 20px;
            background: #f5f5f5;
        }}
        h1 {{ text-align: center; color: #333; }}
        .comparison {{
            display: flex;
            gap: 20px;
            justify-content: center;
            flex-wrap: wrap;
        }}
        .model-container {{
            background: white;
            border-radius: 12px;
            padding: 20px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}
        .model-container h2 {{
            margin-top: 0;
            text-align: center;
        }}
        .old h2 {{ color: #e74c3c; }}
        .new h2 {{ color: #27ae60; }}
        model-viewer {{
            width: 400px;
            height: 400px;
            background: #f8f8f8;
            border-radius: 8px;
        }}
        .info {{
            margin-top: 10px;
            font-size: 12px;
            color: #666;
            text-align: center;
        }}
        .legend {{
            text-align: center;
            margin: 20px 0;
            padding: 15px;
            background: white;
            border-radius: 8px;
            max-width: 600px;
            margin-left: auto;
            margin-right: auto;
        }}
    </style>
</head>
<body>
    <h1>A/B Comparison: {item_name}</h1>
    
    <div class="legend">
        <strong>OLD:</strong> Default settings (no tuning) | 
        <strong>NEW:</strong> FOOD_SAFE preset (HD texture, controlled geometry, aligned)
    </div>
    
    <div class="comparison">
        <div class="model-container old">
            <h2>OLD (Default)</h2>
            <model-viewer
                src="{old_url}"
                camera-controls
                auto-rotate
                shadow-intensity="1"
                environment-image="neutral"
            ></model-viewer>
            <div class="info">Default Tripo settings</div>
        </div>
        
        <div class="model-container new">
            <h2>NEW (FOOD_SAFE)</h2>
            <model-viewer
                src="{new_url}"
                camera-controls
                auto-rotate
                shadow-intensity="1"
                environment-image="neutral"
            ></model-viewer>
            <div class="info">HD textures, face_limit=20k, align_image</div>
        </div>
    </div>
</body>
</html>
"""
    from fastapi.responses import HTMLResponse
    return HTMLResponse(content=html)
