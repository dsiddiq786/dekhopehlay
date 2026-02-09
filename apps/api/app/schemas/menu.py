from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID
from datetime import datetime


class MenuBase(BaseModel):
    """Base menu schema."""
    name: str
    description: Optional[str] = None
    is_active: bool = True


class MenuCreate(MenuBase):
    """Schema for creating a menu."""
    slug: Optional[str] = None  # Auto-generated if not provided


class MenuUpdate(BaseModel):
    """Schema for updating a menu."""
    name: Optional[str] = None
    description: Optional[str] = None
    slug: Optional[str] = None
    is_active: Optional[bool] = None


class MenuResponse(MenuBase):
    """Schema for menu response."""
    id: UUID
    owner_id: UUID
    slug: str
    qr_code_url: Optional[str]
    qr_code_pdf_url: Optional[str]
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class MenuWithItemsResponse(MenuResponse):
    """Schema for menu response with items."""
    items: List["ItemResponse"] = []
    
    class Config:
        from_attributes = True


class MenuPublicResponse(BaseModel):
    """Schema for public menu response."""
    id: UUID
    name: str
    description: Optional[str]
    slug: str
    owner_name: str
    owner_logo: Optional[str]
    items: List["ItemPublicResponse"] = []
    # QR Instance tracking (populated when ?q=token is provided)
    qr_instance_id: Optional[str] = None
    qr_instance_label: Optional[str] = None
    
    class Config:
        from_attributes = True


# Import here to avoid circular imports
from app.schemas.item import ItemResponse, ItemPublicResponse
MenuWithItemsResponse.model_rebuild()
MenuPublicResponse.model_rebuild()
