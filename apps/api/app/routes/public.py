from uuid import UUID
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.menu import MenuService
from app.services.item import ItemService
from app.services.qr_instance import QRInstanceService
from app.repositories.owner import OwnerRepository
from app.models.model_asset import ModelAsset
from app.schemas.menu import MenuPublicResponse
from app.schemas.item import ItemPublicResponse, ModelFramingData

router = APIRouter()


async def get_model_framing(db: AsyncSession, item_id: UUID) -> Optional[ModelFramingData]:
    """Get model framing data for an item from model_assets."""
    result = await db.execute(
        select(ModelAsset)
        .where(ModelAsset.item_id == item_id, ModelAsset.status == "completed")
        .order_by(ModelAsset.created_at.desc())
        .limit(1)
    )
    asset = result.scalar_one_or_none()
    
    if asset:
        return ModelFramingData(
            camera_orbit=asset.camera_orbit or "0deg 75deg 105%",
            camera_target=asset.camera_target or "auto auto auto",
            field_of_view=asset.field_of_view or "30deg",
            ar_scale=asset.ar_scale or "fixed",
            ar_placement=asset.ar_placement or "floor",
            scale_factor=asset.scale_factor or 1.0,
            quality_score=asset.quality_score,
        )
    return None


@router.get("/menus/{slug}", response_model=MenuPublicResponse)
async def get_public_menu(
    slug: str,
    q: Optional[str] = Query(None, description="QR instance token for tracking"),
    db: AsyncSession = Depends(get_db)
):
    """
    Get a public menu by slug.
    This is the endpoint accessed when scanning a QR code.
    
    If `q` parameter is provided, it's a signed QR token that identifies
    which specific QR instance was scanned (e.g., Table 5 vs Wall Poster).
    """
    menu_service = MenuService(db)
    owner_repo = OwnerRepository(db)
    
    # If QR token provided, verify and track
    qr_instance_id = None
    qr_instance_label = None
    if q:
        qr_service = QRInstanceService(db)
        token_info = await qr_service.resolve_token(q)
        if token_info and token_info.get("valid"):
            qr_instance_id = token_info.get("qr_instance_id")
            qr_instance_label = token_info.get("label")
            # Note: scan is already recorded in resolve_token
    
    menu = await menu_service.get_public_menu(slug)
    owner = await owner_repo.get_by_id(menu.owner_id)
    
    # Filter to only active items and add model framing
    active_items = [item for item in menu.items if item.is_active]
    
    # Build item responses with model framing
    item_responses = []
    for item in active_items:
        framing = await get_model_framing(db, item.id)
        item_resp = ItemPublicResponse.model_validate(item)
        item_resp.model_framing = framing
        item_responses.append(item_resp)
    
    return MenuPublicResponse(
        id=menu.id,
        name=menu.name,
        description=menu.description,
        slug=menu.slug,
        owner_name=owner.business_name if owner else "Unknown",
        owner_logo=owner.logo_url if owner else None,
        items=item_responses,
        qr_instance_id=str(qr_instance_id) if qr_instance_id else None,
        qr_instance_label=qr_instance_label,
    )


@router.get("/menus/{slug}/items/{item_id}", response_model=ItemPublicResponse)
async def get_public_item(
    slug: str,
    item_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Get a single item from a public menu with model framing data."""
    menu_service = MenuService(db)
    item_service = ItemService(db)
    
    # Verify menu exists
    menu = await menu_service.get_public_menu(slug)
    
    # Get item
    item = await item_service.get_public_item(menu.id, item_id)
    
    # Add model framing data
    framing = await get_model_framing(db, item.id)
    item_resp = ItemPublicResponse.model_validate(item)
    item_resp.model_framing = framing
    
    return item_resp
