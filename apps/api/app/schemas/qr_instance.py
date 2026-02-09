"""Schemas for QR Instance API."""
from pydantic import BaseModel, Field
from typing import Optional
from uuid import UUID
from datetime import datetime


class QRInstanceCreate(BaseModel):
    """Schema for creating a new QR instance."""
    label: str = Field(..., min_length=1, max_length=100, description="Label for this QR placement (e.g., 'Table 5')")
    placement: str = Field(default="table_tent", description="Placement type: table_tent, wall_poster, sticker, packaging")


class QRInstanceUpdate(BaseModel):
    """Schema for updating a QR instance."""
    label: Optional[str] = Field(None, min_length=1, max_length=100)
    placement: Optional[str] = None
    is_active: Optional[bool] = None


class QRInstanceResponse(BaseModel):
    """Schema for QR instance response."""
    id: UUID
    menu_id: UUID
    label: str
    placement: str
    qr_image_url: Optional[str] = None
    qr_pdf_url: Optional[str] = None
    scan_count: int = 0
    last_scan_at: Optional[datetime] = None
    is_active: bool = True
    created_at: datetime
    
    class Config:
        from_attributes = True


class QRInstanceListResponse(BaseModel):
    """Schema for listing QR instances."""
    instances: list[QRInstanceResponse]
    total: int


class QRTokenPayload(BaseModel):
    """Schema for decoded QR token payload."""
    menu_id: UUID
    qr_instance_id: Optional[UUID] = None
    label: Optional[str] = None
    placement: Optional[str] = None
    valid: bool = True
