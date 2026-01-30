from pydantic import BaseModel
from typing import Optional
from uuid import UUID
from datetime import datetime


class PlanBase(BaseModel):
    """Base plan schema."""
    name: str
    description: Optional[str] = None
    max_menus: int = 2
    max_items_total: int = 20
    max_storage_mb: int = 500
    max_model_size_mb: int = 10
    analytics_retention_days: int = 30
    model_quality_tier: str = "standard"
    price_pkr: Optional[int] = 0
    is_active: bool = True
    is_default: bool = False
    sort_order: int = 0


class PlanCreate(PlanBase):
    """Schema for creating a plan."""
    pass


class PlanUpdate(BaseModel):
    """Schema for updating a plan."""
    name: Optional[str] = None
    description: Optional[str] = None
    max_menus: Optional[int] = None
    max_items_total: Optional[int] = None
    max_storage_mb: Optional[int] = None
    max_model_size_mb: Optional[int] = None
    analytics_retention_days: Optional[int] = None
    model_quality_tier: Optional[str] = None
    price_pkr: Optional[int] = None
    is_active: Optional[bool] = None
    is_default: Optional[bool] = None
    sort_order: Optional[int] = None


class PlanResponse(PlanBase):
    """Schema for plan response."""
    id: UUID
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
