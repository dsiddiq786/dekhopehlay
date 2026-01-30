from typing import Optional, List, Dict
from uuid import UUID
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.setting import SystemSetting, OwnerSetting


class SystemSettingRepository:
    """Repository for system settings."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def get_by_key(self, key: str) -> Optional[SystemSetting]:
        """Get a setting by key."""
        result = await self.session.execute(
            select(SystemSetting).where(SystemSetting.key == key)
        )
        return result.scalar_one_or_none()
    
    async def get_all(self) -> List[SystemSetting]:
        """Get all system settings."""
        result = await self.session.execute(
            select(SystemSetting).order_by(SystemSetting.category, SystemSetting.key)
        )
        return list(result.scalars().all())
    
    async def get_by_category(self, category: str) -> List[SystemSetting]:
        """Get settings by category."""
        result = await self.session.execute(
            select(SystemSetting)
            .where(SystemSetting.category == category)
            .order_by(SystemSetting.key)
        )
        return list(result.scalars().all())
    
    async def get_public_settings(self) -> List[SystemSetting]:
        """Get all public settings (visible to owners)."""
        result = await self.session.execute(
            select(SystemSetting)
            .where(SystemSetting.is_public == True)
            .order_by(SystemSetting.key)
        )
        return list(result.scalars().all())
    
    async def create(self, setting: SystemSetting) -> SystemSetting:
        """Create a new system setting."""
        self.session.add(setting)
        await self.session.flush()
        await self.session.refresh(setting)
        return setting
    
    async def update(self, setting: SystemSetting) -> SystemSetting:
        """Update a system setting."""
        await self.session.flush()
        await self.session.refresh(setting)
        return setting
    
    async def delete(self, key: str) -> bool:
        """Delete a system setting by key."""
        result = await self.session.execute(
            delete(SystemSetting).where(SystemSetting.key == key)
        )
        return result.rowcount > 0
    
    async def get_as_dict(self, public_only: bool = False) -> Dict[str, str]:
        """Get all settings as a dictionary."""
        if public_only:
            settings = await self.get_public_settings()
        else:
            settings = await self.get_all()
        return {s.key: s.value or "" for s in settings}


class OwnerSettingRepository:
    """Repository for owner-specific settings."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
    
    async def get_by_key(self, owner_id: UUID, key: str) -> Optional[OwnerSetting]:
        """Get a setting by owner and key."""
        result = await self.session.execute(
            select(OwnerSetting)
            .where(OwnerSetting.owner_id == owner_id)
            .where(OwnerSetting.key == key)
        )
        return result.scalar_one_or_none()
    
    async def get_all_for_owner(self, owner_id: UUID) -> List[OwnerSetting]:
        """Get all settings for an owner."""
        result = await self.session.execute(
            select(OwnerSetting)
            .where(OwnerSetting.owner_id == owner_id)
            .order_by(OwnerSetting.key)
        )
        return list(result.scalars().all())
    
    async def create(self, setting: OwnerSetting) -> OwnerSetting:
        """Create a new owner setting."""
        self.session.add(setting)
        await self.session.flush()
        await self.session.refresh(setting)
        return setting
    
    async def update(self, setting: OwnerSetting) -> OwnerSetting:
        """Update an owner setting."""
        await self.session.flush()
        await self.session.refresh(setting)
        return setting
    
    async def delete(self, owner_id: UUID, key: str) -> bool:
        """Delete an owner setting."""
        result = await self.session.execute(
            delete(OwnerSetting)
            .where(OwnerSetting.owner_id == owner_id)
            .where(OwnerSetting.key == key)
        )
        return result.rowcount > 0
    
    async def get_as_dict(self, owner_id: UUID) -> Dict[str, str]:
        """Get all settings for an owner as a dictionary."""
        settings = await self.get_all_for_owner(owner_id)
        return {s.key: s.value or "" for s in settings}
