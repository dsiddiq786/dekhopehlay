from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime
from decimal import Decimal


class ItemBase(BaseModel):
    """Base item schema."""
    name: str
    description: Optional[str] = None
    price_pkr: Decimal
    tags: List[str] = []
    specs: Dict[str, Any] = {}
    sort_order: int = 0
    is_active: bool = True
    is_featured: bool = False


class ItemCreate(ItemBase):
    """Schema for creating an item."""
    menu_id: UUID
    category: Optional[str] = None  # For grouping: Appetizers, Mains, etc.
    poster_url: str
    poster_s3_key: Optional[str] = None
    model_url: Optional[str] = None  # Optional - will be auto-generated from image
    model_s3_key: Optional[str] = None
    auto_generate_3d: bool = True  # Whether to auto-generate 3D model from poster


class ItemUpdate(BaseModel):
    """Schema for updating an item."""
    name: Optional[str] = None
    description: Optional[str] = None
    price_pkr: Optional[Decimal] = None
    category: Optional[str] = None
    tags: Optional[List[str]] = None
    specs: Optional[Dict[str, Any]] = None
    poster_url: Optional[str] = None
    poster_s3_key: Optional[str] = None
    model_url: Optional[str] = None
    model_s3_key: Optional[str] = None
    sort_order: Optional[int] = None
    is_active: Optional[bool] = None
    is_featured: Optional[bool] = None


class ItemResponse(ItemBase):
    """Schema for item response."""
    id: UUID
    menu_id: UUID
    category: Optional[str] = None
    poster_url: str
    poster_s3_key: Optional[str]
    model_url: Optional[str]
    model_s3_key: Optional[str]
    model_url_lod_med: Optional[str]
    model_url_lod_low: Optional[str]
    model_size_bytes: int
    model_processing_status: str
    model_generation_task_id: Optional[str] = None
    model_generation_provider: Optional[str] = None
    model_generation_progress: int = 0
    model_generation_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True


class ModelFramingData(BaseModel):
    """Schema for model framing/AR data."""
    camera_orbit: str = "0deg 75deg 105%"
    camera_target: str = "auto auto auto"
    field_of_view: str = "30deg"
    ar_scale: str = "fixed"
    ar_placement: str = "floor"
    scale_factor: float = 1.0
    quality_score: Optional[int] = None


class ItemPublicResponse(BaseModel):
    """Schema for public item response (customer view)."""
    id: UUID
    name: str
    description: Optional[str]
    price_pkr: Decimal
    category: Optional[str] = None
    tags: List[str]
    specs: Dict[str, Any]
    poster_url: str
    model_url: Optional[str]
    model_url_lod_med: Optional[str]
    model_url_lod_low: Optional[str]
    model_processing_status: str = "completed"
    model_generation_progress: int = 100
    is_featured: bool
    sort_order: int
    # Model framing data for AR (from model_assets)
    model_framing: Optional[ModelFramingData] = None
    
    class Config:
        from_attributes = True
