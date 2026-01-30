from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import datetime
from app.models.asset import AssetType


class AssetCreate(BaseModel):
    """Schema for creating an asset record."""
    item_id: Optional[UUID] = None
    owner_id: Optional[UUID] = None
    menu_id: Optional[UUID] = None
    asset_type: AssetType
    filename: str
    s3_key: str
    url: str
    size_bytes: int = 0
    mime_type: Optional[str] = None


class AssetResponse(BaseModel):
    """Schema for asset response."""
    id: UUID
    item_id: Optional[UUID]
    owner_id: Optional[UUID]
    menu_id: Optional[UUID]
    asset_type: AssetType
    filename: str
    s3_key: str
    url: str
    size_bytes: int
    mime_type: Optional[str]
    status: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class PresignedUploadRequest(BaseModel):
    """Schema for requesting a presigned upload URL."""
    filename: str
    content_type: str
    size_bytes: int
    asset_type: AssetType


class PresignedUploadResponse(BaseModel):
    """Schema for presigned upload URL response."""
    upload_url: str
    s3_key: str
    public_url: str
    expires_in: int = 3600


class UploadConfirmRequest(BaseModel):
    """Schema for confirming an upload."""
    s3_key: str
    asset_type: AssetType
    item_id: Optional[UUID] = None
    menu_id: Optional[UUID] = None
