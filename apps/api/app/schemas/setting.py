from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime


# System Settings
class SystemSettingCreate(BaseModel):
    """Schema for creating a system setting."""
    key: str
    value: Optional[str] = None
    description: Optional[str] = None
    category: str = "general"
    is_public: bool = False


class SystemSettingUpdate(BaseModel):
    """Schema for updating a system setting."""
    value: Optional[str] = None
    description: Optional[str] = None
    category: Optional[str] = None
    is_public: Optional[bool] = None


class SystemSettingResponse(BaseModel):
    """Schema for system setting response."""
    id: UUID
    key: str
    value: Optional[str]
    description: Optional[str]
    category: str
    is_public: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class SystemSettingBulkUpdate(BaseModel):
    """Schema for bulk updating settings."""
    settings: Dict[str, str]  # key -> value mapping


# Owner Settings
class OwnerSettingCreate(BaseModel):
    """Schema for creating an owner setting."""
    key: str
    value: Optional[str] = None


class OwnerSettingUpdate(BaseModel):
    """Schema for updating an owner setting."""
    value: Optional[str] = None


class OwnerSettingResponse(BaseModel):
    """Schema for owner setting response."""
    id: UUID
    owner_id: UUID
    key: str
    value: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class OwnerSettingBulkUpdate(BaseModel):
    """Schema for bulk updating owner settings."""
    settings: Dict[str, str]  # key -> value mapping


# Combined settings response
class AllSettingsResponse(BaseModel):
    """Combined system and owner settings."""
    system: Dict[str, str]
    owner: Dict[str, str]
