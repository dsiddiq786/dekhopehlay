from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Dict
from uuid import UUID

from app.core.database import get_db
from app.core.security import require_super_admin, require_owner
from app.services.setting import SettingService
from app.schemas.setting import (
    SystemSettingCreate, SystemSettingUpdate, SystemSettingResponse,
    SystemSettingBulkUpdate, OwnerSettingBulkUpdate, AllSettingsResponse
)

router = APIRouter(prefix="/settings", tags=["settings"])


# Admin routes for system settings
@router.get("/system", response_model=List[SystemSettingResponse])
async def get_all_system_settings(
    admin: dict = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db)
):
    """Get all system settings (admin only)."""
    service = SettingService(db)
    return await service.get_all_system_settings()


@router.get("/system/{key}", response_model=SystemSettingResponse)
async def get_system_setting(
    key: str,
    admin: dict = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db)
):
    """Get a system setting by key (admin only)."""
    service = SettingService(db)
    setting = await service.system_repo.get_by_key(key)
    if not setting:
        raise HTTPException(status_code=404, detail="Setting not found")
    return setting


@router.post("/system", response_model=SystemSettingResponse, status_code=status.HTTP_201_CREATED)
async def create_system_setting(
    data: SystemSettingCreate,
    admin: dict = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db)
):
    """Create a new system setting (admin only)."""
    service = SettingService(db)
    
    # Check if key already exists
    existing = await service.system_repo.get_by_key(data.key)
    if existing:
        raise HTTPException(status_code=400, detail="Setting key already exists")
    
    setting = await service.create_system_setting(data)
    await db.commit()
    return setting


@router.put("/system/{key}", response_model=SystemSettingResponse)
async def update_system_setting(
    key: str,
    data: SystemSettingUpdate,
    admin: dict = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db)
):
    """Update a system setting (admin only)."""
    service = SettingService(db)
    setting = await service.update_system_setting(key, data)
    if not setting:
        raise HTTPException(status_code=404, detail="Setting not found")
    await db.commit()
    return setting


@router.put("/system/bulk/update")
async def bulk_update_system_settings(
    data: SystemSettingBulkUpdate,
    admin: dict = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db)
):
    """Bulk update system settings (admin only)."""
    service = SettingService(db)
    count = await service.bulk_update_system_settings(data.settings)
    await db.commit()
    return {"message": f"Updated {count} settings"}


@router.delete("/system/{key}")
async def delete_system_setting(
    key: str,
    admin: dict = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db)
):
    """Delete a system setting (admin only)."""
    service = SettingService(db)
    deleted = await service.delete_system_setting(key)
    if not deleted:
        raise HTTPException(status_code=404, detail="Setting not found")
    await db.commit()
    return {"message": "Setting deleted"}


@router.post("/system/initialize")
async def initialize_default_settings(
    admin: dict = Depends(require_super_admin),
    db: AsyncSession = Depends(get_db)
):
    """Initialize default system settings (admin only)."""
    service = SettingService(db)
    count = await service.initialize_default_settings()
    return {"message": f"Initialized {count} default settings"}


# Owner routes for their settings
@router.get("/owner", response_model=Dict[str, str])
async def get_owner_settings(
    owner_id: UUID = Depends(require_owner),
    db: AsyncSession = Depends(get_db)
):
    """Get all settings for the current owner."""
    service = SettingService(db)
    return await service.get_all_owner_settings(owner_id)


@router.put("/owner")
async def update_owner_settings(
    data: OwnerSettingBulkUpdate,
    owner_id: UUID = Depends(require_owner),
    db: AsyncSession = Depends(get_db)
):
    """Update owner settings."""
    service = SettingService(db)
    count = await service.bulk_update_owner_settings(owner_id, data.settings)
    await db.commit()
    return {"message": f"Updated {count} settings"}


@router.get("/owner/{key}")
async def get_owner_setting(
    key: str,
    owner_id: UUID = Depends(require_owner),
    db: AsyncSession = Depends(get_db)
):
    """Get a specific owner setting."""
    service = SettingService(db)
    value = await service.get_owner_setting(owner_id, key)
    return {"key": key, "value": value}


@router.put("/owner/{key}")
async def set_owner_setting(
    key: str,
    value: str,
    owner_id: UUID = Depends(require_owner),
    db: AsyncSession = Depends(get_db)
):
    """Set a specific owner setting."""
    service = SettingService(db)
    setting = await service.upsert_owner_setting(owner_id, key, value)
    await db.commit()
    return {"key": setting.key, "value": setting.value}


# Public routes (for getting public settings)
@router.get("/public", response_model=Dict[str, str])
async def get_public_settings(
    db: AsyncSession = Depends(get_db)
):
    """Get all public system settings."""
    service = SettingService(db)
    return await service.get_public_system_settings()


@router.get("/combined", response_model=AllSettingsResponse)
async def get_combined_settings(
    owner_id: UUID = Depends(require_owner),
    db: AsyncSession = Depends(get_db)
):
    """Get combined system and owner settings."""
    service = SettingService(db)
    result = await service.get_combined_settings(owner_id)
    return AllSettingsResponse(
        system=result["system"],
        owner=result["owner"]
    )
