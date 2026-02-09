from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_owner
from app.services.owner import OwnerService
from app.services.menu import MenuService
from app.services.item import ItemService
from app.services.upload import UploadService
from app.services.plan_enforcement import PlanEnforcementService
from app.services.analytics import AnalyticsService
from app.services.setting import SettingService
from app.services.qr_instance import QRInstanceService
from app.schemas.owner import OwnerUpdate, OwnerResponse
from app.schemas.menu import MenuCreate, MenuUpdate, MenuResponse, MenuWithItemsResponse
from app.schemas.item import ItemCreate, ItemUpdate, ItemResponse
from app.schemas.asset import PresignedUploadRequest, PresignedUploadResponse, UploadConfirmRequest
from app.schemas.analytics import AnalyticsDashboard
from app.schemas.qr_instance import QRInstanceCreate, QRInstanceUpdate, QRInstanceResponse, QRInstanceListResponse

router = APIRouter()


def get_owner_id(token_data: dict = Depends(require_owner)) -> UUID:
    """Extract owner ID from token."""
    return UUID(token_data["sub"])


# === Profile ===

@router.get("/profile", response_model=OwnerResponse)
async def get_profile(
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Get current owner's profile."""
    owner_service = OwnerService(db)
    owner = await owner_service.get_owner_with_plan(owner_id)
    return OwnerResponse.model_validate(owner)


@router.put("/profile", response_model=OwnerResponse)
async def update_profile(
    update_data: OwnerUpdate,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Update current owner's profile."""
    owner_service = OwnerService(db)
    owner = await owner_service.update_owner(owner_id, update_data)
    return OwnerResponse.model_validate(owner)


@router.get("/usage")
async def get_usage_summary(
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Get current usage vs plan limits."""
    plan_service = PlanEnforcementService(db)
    return await plan_service.get_usage_summary(owner_id)


# === Menus ===

@router.get("/menus", response_model=List[MenuResponse])
async def list_menus(
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    include_inactive: bool = False,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """List all menus for current owner."""
    menu_service = MenuService(db)
    menus = await menu_service.get_menus_by_owner(owner_id, skip, limit, include_inactive)
    return [MenuResponse.model_validate(m) for m in menus]


@router.post("/menus", response_model=MenuResponse)
async def create_menu(
    menu_data: MenuCreate,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Create a new menu."""
    # Get QR base URL from settings
    setting_service = SettingService(db)
    qr_base_url = await setting_service.get_qr_base_url()
    
    menu_service = MenuService(db, qr_base_url)
    menu = await menu_service.create_menu(owner_id, menu_data)
    await db.commit()
    return MenuResponse.model_validate(menu)


@router.get("/menus/{menu_id}", response_model=MenuWithItemsResponse)
async def get_menu(
    menu_id: UUID,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Get a menu with its items."""
    menu_service = MenuService(db)
    menu = await menu_service.get_menu_with_items(owner_id, menu_id)
    return MenuWithItemsResponse.model_validate(menu)


@router.put("/menus/{menu_id}", response_model=MenuResponse)
async def update_menu(
    menu_id: UUID,
    update_data: MenuUpdate,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Update a menu."""
    menu_service = MenuService(db)
    menu = await menu_service.update_menu(owner_id, menu_id, update_data)
    return MenuResponse.model_validate(menu)


@router.delete("/menus/{menu_id}")
async def delete_menu(
    menu_id: UUID,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Delete a menu and all its items."""
    menu_service = MenuService(db)
    await menu_service.delete_menu(owner_id, menu_id)
    return {"message": "Menu deleted"}


@router.post("/menus/{menu_id}/regenerate-qr", response_model=MenuResponse)
async def regenerate_menu_qr(
    menu_id: UUID,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Regenerate QR code for a menu."""
    # Get QR base URL from settings
    setting_service = SettingService(db)
    qr_base_url = await setting_service.get_qr_base_url()
    
    menu_service = MenuService(db, qr_base_url)
    menu = await menu_service.regenerate_qr(owner_id, menu_id)
    await db.commit()
    return MenuResponse.model_validate(menu)


# === QR Instances ===

@router.get("/menus/{menu_id}/qr-instances", response_model=QRInstanceListResponse)
async def list_qr_instances(
    menu_id: UUID,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """List all QR instances for a menu."""
    # Verify menu belongs to owner
    menu_service = MenuService(db)
    await menu_service.get_menu(owner_id, menu_id)  # Will raise if not found
    
    qr_service = QRInstanceService(db)
    instances = await qr_service.get_instances_for_menu(menu_id)
    return QRInstanceListResponse(
        instances=[QRInstanceResponse.model_validate(i) for i in instances],
        total=len(instances)
    )


@router.post("/menus/{menu_id}/qr-instances", response_model=QRInstanceResponse)
async def create_qr_instance(
    menu_id: UUID,
    instance_data: QRInstanceCreate,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Create a new QR instance for a menu (e.g., Table 5, Wall Poster)."""
    # Verify menu belongs to owner
    menu_service = MenuService(db)
    await menu_service.get_menu(owner_id, menu_id)  # Will raise if not found
    
    qr_service = QRInstanceService(db)
    instance = await qr_service.create_instance(
        menu_id=menu_id,
        label=instance_data.label,
        placement=instance_data.placement,
    )
    return QRInstanceResponse.model_validate(instance)


@router.get("/qr-instances/{instance_id}", response_model=QRInstanceResponse)
async def get_qr_instance(
    instance_id: UUID,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Get a specific QR instance."""
    from fastapi import HTTPException
    
    qr_service = QRInstanceService(db)
    instance = await qr_service.get_instance(instance_id)
    
    if not instance:
        raise HTTPException(status_code=404, detail="QR instance not found")
    
    # Verify ownership through menu
    menu_service = MenuService(db)
    await menu_service.get_menu(owner_id, instance.menu_id)
    
    return QRInstanceResponse.model_validate(instance)


@router.put("/qr-instances/{instance_id}", response_model=QRInstanceResponse)
async def update_qr_instance(
    instance_id: UUID,
    update_data: QRInstanceUpdate,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Update a QR instance."""
    from fastapi import HTTPException
    
    qr_service = QRInstanceService(db)
    instance = await qr_service.get_instance(instance_id)
    
    if not instance:
        raise HTTPException(status_code=404, detail="QR instance not found")
    
    # Verify ownership through menu
    menu_service = MenuService(db)
    await menu_service.get_menu(owner_id, instance.menu_id)
    
    updated = await qr_service.update_instance(
        instance_id=instance_id,
        label=update_data.label,
        placement=update_data.placement,
        is_active=update_data.is_active,
    )
    return QRInstanceResponse.model_validate(updated)


@router.delete("/qr-instances/{instance_id}")
async def delete_qr_instance(
    instance_id: UUID,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Delete a QR instance."""
    from fastapi import HTTPException
    
    qr_service = QRInstanceService(db)
    instance = await qr_service.get_instance(instance_id)
    
    if not instance:
        raise HTTPException(status_code=404, detail="QR instance not found")
    
    # Verify ownership through menu
    menu_service = MenuService(db)
    await menu_service.get_menu(owner_id, instance.menu_id)
    
    await qr_service.delete_instance(instance_id)
    return {"message": "QR instance deleted"}


# === Items ===

@router.get("/menus/{menu_id}/items", response_model=List[ItemResponse])
async def list_items(
    menu_id: UUID,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    include_inactive: bool = False,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """List all items in a menu."""
    item_service = ItemService(db)
    items = await item_service.get_items_by_menu(owner_id, menu_id, skip, limit, include_inactive)
    return [ItemResponse.model_validate(i) for i in items]


@router.post("/items", response_model=ItemResponse)
async def create_item(
    item_data: ItemCreate,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Create a new menu item."""
    item_service = ItemService(db)
    item = await item_service.create_item(owner_id, item_data)
    return ItemResponse.model_validate(item)


@router.get("/items/{item_id}", response_model=ItemResponse)
async def get_item(
    item_id: UUID,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Get an item."""
    item_service = ItemService(db)
    item = await item_service.get_item(owner_id, item_id)
    return ItemResponse.model_validate(item)


@router.put("/items/{item_id}", response_model=ItemResponse)
async def update_item(
    item_id: UUID,
    update_data: ItemUpdate,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Update an item."""
    item_service = ItemService(db)
    item = await item_service.update_item(owner_id, item_id, update_data)
    return ItemResponse.model_validate(item)


@router.delete("/items/{item_id}")
async def delete_item(
    item_id: UUID,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Delete an item."""
    item_service = ItemService(db)
    await item_service.delete_item(owner_id, item_id)
    return {"message": "Item deleted"}


@router.post("/items/{item_id}/toggle-featured", response_model=ItemResponse)
async def toggle_item_featured(
    item_id: UUID,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Toggle an item's featured status."""
    item_service = ItemService(db)
    item = await item_service.toggle_featured(owner_id, item_id)
    return ItemResponse.model_validate(item)


# === 3D Model Generation ===

@router.get("/items/{item_id}/3d-status", response_model=ItemResponse)
async def check_3d_generation_status(
    item_id: UUID,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Check 3D model generation status and update if ready."""
    item_service = ItemService(db)
    item = await item_service.check_3d_generation_status(owner_id, item_id)
    await db.commit()
    return ItemResponse.model_validate(item)


@router.post("/items/{item_id}/regenerate-3d", response_model=ItemResponse)
async def regenerate_3d_model(
    item_id: UUID,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Restart 3D model generation for an item."""
    item_service = ItemService(db)
    item = await item_service.regenerate_3d_model(owner_id, item_id)
    await db.commit()
    return ItemResponse.model_validate(item)


@router.post("/items/{item_id}/normalize-model")
async def normalize_item_model(
    item_id: UUID,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Normalize an item's 3D model (extract bbox, compute scale, camera framing).
    
    Call this after 3D generation completes to fix AR scale issues.
    """
    from sqlalchemy import select
    from app.models.model_asset import ModelAsset
    from app.services.model_normalizer import normalize_model_asset
    
    # Verify item belongs to owner
    item_service = ItemService(db)
    item = await item_service.get_item(owner_id, item_id)
    
    # Get or create model asset
    result = await db.execute(
        select(ModelAsset)
        .where(ModelAsset.item_id == item_id)
        .order_by(ModelAsset.created_at.desc())
        .limit(1)
    )
    model_asset = result.scalar_one_or_none()
    
    if not model_asset:
        # Create model asset from legacy fields
        if not item.model_url:
            return {"success": False, "error": "Item has no 3D model"}
        
        model_asset = ModelAsset(
            item_id=item_id,
            source="generated",
            provider=item.model_generation_provider,
            task_id=item.model_generation_task_id,
            status="completed",
            progress=100,
            url=item.model_url,
            s3_key=item.model_s3_key,
            size_bytes=item.model_size_bytes or 0,
        )
        db.add(model_asset)
        await db.flush()
    
    # Run normalization
    norm_result = await normalize_model_asset(db, model_asset.id, item_id)
    
    return norm_result


@router.post("/menus/{menu_id}/items/reorder")
async def reorder_items(
    menu_id: UUID,
    item_orders: List[dict],  # [{"id": "uuid", "sort_order": 0}]
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Reorder items in a menu."""
    item_service = ItemService(db)
    items = await item_service.reorder_items(owner_id, menu_id, item_orders)
    return [ItemResponse.model_validate(i) for i in items]


# === Uploads ===

@router.post("/uploads/presign", response_model=PresignedUploadResponse)
async def request_presigned_upload(
    request: PresignedUploadRequest,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Get a presigned URL for direct upload to S3."""
    upload_service = UploadService(db)
    return await upload_service.request_presigned_upload(owner_id, request)


@router.post("/uploads/confirm")
async def confirm_upload(
    request: UploadConfirmRequest,
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Confirm an upload after direct S3 upload."""
    upload_service = UploadService(db)
    return await upload_service.confirm_upload(
        owner_id=owner_id,
        s3_key=request.s3_key,
        asset_type=request.asset_type,
        item_id=request.item_id,
        menu_id=request.menu_id,
    )


from fastapi import UploadFile, File, Form

@router.post("/uploads/direct")
async def direct_upload(
    file: UploadFile = File(...),
    asset_type: str = Form(...),
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Direct file upload through API (bypasses CORS issues with S3)."""
    from app.core.s3 import s3_client
    from app.models.asset import AssetType
    import os
    
    # Validate asset type
    try:
        asset_type_enum = AssetType(asset_type)
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid asset_type: {asset_type}")
    
    # Get file extension
    ext = os.path.splitext(file.filename)[1].lower() if file.filename else ".bin"
    
    # Generate S3 key
    s3_key = s3_client.generate_key(str(owner_id), asset_type, ext)
    
    # Read file content
    content = await file.read()
    
    # Upload to S3
    await s3_client.upload_file(
        key=s3_key,
        data=content,
        content_type=file.content_type or "application/octet-stream"
    )
    
    # Get public URL
    public_url = s3_client.get_public_url(s3_key)
    
    return {
        "url": public_url,
        "s3_key": s3_key,
        "filename": file.filename,
        "size_bytes": len(content),
        "content_type": file.content_type
    }


# === Analytics ===

@router.get("/analytics", response_model=AnalyticsDashboard)
async def get_analytics_dashboard(
    days: int = Query(30, ge=1, le=365),
    db: AsyncSession = Depends(get_db),
    owner_id: UUID = Depends(get_owner_id)
):
    """Get analytics dashboard for current owner."""
    analytics_service = AnalyticsService(db)
    return await analytics_service.get_owner_dashboard(owner_id, days)
