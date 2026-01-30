from typing import Optional, List, Dict
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.setting import SystemSetting, OwnerSetting
from app.repositories.setting import SystemSettingRepository, OwnerSettingRepository
from app.schemas.setting import (
    SystemSettingCreate, SystemSettingUpdate,
    OwnerSettingCreate, OwnerSettingUpdate
)


# Default system settings
DEFAULT_SETTINGS = {
    "qr_base_url": {
        "value": "http://localhost:3000",
        "description": "Base URL for QR codes (e.g., http://localhost:3000 or https://yourdomain.com)",
        "category": "qr",
        "is_public": True
    },
    "site_name": {
        "value": "AR Menu QR",
        "description": "Website/application name",
        "category": "general",
        "is_public": True
    },
    "support_email": {
        "value": "support@armenu.pk",
        "description": "Support email address",
        "category": "general",
        "is_public": True
    },
    "support_whatsapp": {
        "value": "+92 300 0000000",
        "description": "Support WhatsApp number",
        "category": "general",
        "is_public": True
    },
    "analytics_enabled": {
        "value": "true",
        "description": "Enable analytics tracking",
        "category": "analytics",
        "is_public": False
    },
    "max_upload_size_mb": {
        "value": "50",
        "description": "Maximum file upload size in MB",
        "category": "uploads",
        "is_public": True
    },
    "allowed_model_formats": {
        "value": "glb,gltf",
        "description": "Allowed 3D model file formats",
        "category": "uploads",
        "is_public": True
    },
    "currency_symbol": {
        "value": "PKR",
        "description": "Currency symbol for prices",
        "category": "general",
        "is_public": True
    },
    "default_language": {
        "value": "en",
        "description": "Default language code",
        "category": "general",
        "is_public": True
    },
}


class SettingService:
    """Service for managing system and owner settings."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.system_repo = SystemSettingRepository(session)
        self.owner_repo = OwnerSettingRepository(session)
    
    # System settings
    async def get_system_setting(self, key: str) -> Optional[str]:
        """Get a system setting value by key."""
        setting = await self.system_repo.get_by_key(key)
        if setting:
            return setting.value
        # Return default if exists
        if key in DEFAULT_SETTINGS:
            return DEFAULT_SETTINGS[key]["value"]
        return None
    
    async def get_all_system_settings(self) -> List[SystemSetting]:
        """Get all system settings."""
        return await self.system_repo.get_all()
    
    async def get_public_system_settings(self) -> Dict[str, str]:
        """Get all public system settings as a dictionary."""
        return await self.system_repo.get_as_dict(public_only=True)
    
    async def create_system_setting(
        self,
        data: SystemSettingCreate
    ) -> SystemSetting:
        """Create a new system setting."""
        setting = SystemSetting(
            key=data.key,
            value=data.value,
            description=data.description,
            category=data.category,
            is_public=data.is_public
        )
        return await self.system_repo.create(setting)
    
    async def update_system_setting(
        self,
        key: str,
        data: SystemSettingUpdate
    ) -> Optional[SystemSetting]:
        """Update a system setting."""
        setting = await self.system_repo.get_by_key(key)
        if not setting:
            return None
        
        if data.value is not None:
            setting.value = data.value
        if data.description is not None:
            setting.description = data.description
        if data.category is not None:
            setting.category = data.category
        if data.is_public is not None:
            setting.is_public = data.is_public
        
        return await self.system_repo.update(setting)
    
    async def upsert_system_setting(
        self,
        key: str,
        value: str,
        description: Optional[str] = None,
        category: str = "general",
        is_public: bool = False
    ) -> SystemSetting:
        """Create or update a system setting."""
        setting = await self.system_repo.get_by_key(key)
        if setting:
            setting.value = value
            if description:
                setting.description = description
            return await self.system_repo.update(setting)
        else:
            setting = SystemSetting(
                key=key,
                value=value,
                description=description,
                category=category,
                is_public=is_public
            )
            return await self.system_repo.create(setting)
    
    async def bulk_update_system_settings(
        self,
        settings: Dict[str, str]
    ) -> int:
        """Bulk update system settings."""
        count = 0
        for key, value in settings.items():
            setting = await self.system_repo.get_by_key(key)
            if setting:
                setting.value = value
                await self.system_repo.update(setting)
                count += 1
        return count
    
    async def delete_system_setting(self, key: str) -> bool:
        """Delete a system setting."""
        return await self.system_repo.delete(key)
    
    async def initialize_default_settings(self) -> int:
        """Initialize default settings if they don't exist."""
        count = 0
        for key, data in DEFAULT_SETTINGS.items():
            existing = await self.system_repo.get_by_key(key)
            if not existing:
                setting = SystemSetting(
                    key=key,
                    value=data["value"],
                    description=data["description"],
                    category=data["category"],
                    is_public=data["is_public"]
                )
                await self.system_repo.create(setting)
                count += 1
        await self.session.commit()
        return count
    
    # Owner settings
    async def get_owner_setting(
        self,
        owner_id: UUID,
        key: str
    ) -> Optional[str]:
        """Get an owner setting value."""
        setting = await self.owner_repo.get_by_key(owner_id, key)
        return setting.value if setting else None
    
    async def get_all_owner_settings(
        self,
        owner_id: UUID
    ) -> Dict[str, str]:
        """Get all settings for an owner as a dictionary."""
        return await self.owner_repo.get_as_dict(owner_id)
    
    async def upsert_owner_setting(
        self,
        owner_id: UUID,
        key: str,
        value: str
    ) -> OwnerSetting:
        """Create or update an owner setting."""
        setting = await self.owner_repo.get_by_key(owner_id, key)
        if setting:
            setting.value = value
            return await self.owner_repo.update(setting)
        else:
            setting = OwnerSetting(
                owner_id=owner_id,
                key=key,
                value=value
            )
            return await self.owner_repo.create(setting)
    
    async def bulk_update_owner_settings(
        self,
        owner_id: UUID,
        settings: Dict[str, str]
    ) -> int:
        """Bulk update owner settings."""
        count = 0
        for key, value in settings.items():
            await self.upsert_owner_setting(owner_id, key, value)
            count += 1
        return count
    
    async def delete_owner_setting(
        self,
        owner_id: UUID,
        key: str
    ) -> bool:
        """Delete an owner setting."""
        return await self.owner_repo.delete(owner_id, key)
    
    # Combined
    async def get_combined_settings(
        self,
        owner_id: Optional[UUID] = None
    ) -> Dict[str, Dict[str, str]]:
        """Get combined system and owner settings."""
        result = {
            "system": await self.system_repo.get_as_dict(public_only=True)
        }
        if owner_id:
            result["owner"] = await self.owner_repo.get_as_dict(owner_id)
        else:
            result["owner"] = {}
        return result
    
    # Helper to get QR base URL
    async def get_qr_base_url(self) -> str:
        """Get the QR code base URL."""
        url = await self.get_system_setting("qr_base_url")
        return url or "http://localhost:3000"
