from pydantic import BaseModel, EmailStr
from typing import Optional
from uuid import UUID
from datetime import datetime
from app.models.owner import OwnerStatus


class OwnerSignup(BaseModel):
    """Schema for owner registration."""
    email: EmailStr
    password: str
    business_name: str
    category: Optional[str] = None
    phone: str
    whatsapp: Optional[str] = None
    address: Optional[str] = None
    payment_account: Optional[str] = None  # Easypaisa/JazzCash number


class OwnerLogin(BaseModel):
    """Schema for owner login."""
    email: EmailStr
    password: str


class OwnerUpdate(BaseModel):
    """Schema for updating owner profile."""
    business_name: Optional[str] = None
    category: Optional[str] = None
    phone: Optional[str] = None
    whatsapp: Optional[str] = None
    address: Optional[str] = None
    payment_account: Optional[str] = None
    logo_url: Optional[str] = None


class OwnerApproval(BaseModel):
    """Schema for admin approving/rejecting owner."""
    status: OwnerStatus
    rejection_reason: Optional[str] = None
    plan_id: Optional[UUID] = None  # Assign plan on approval


class OwnerResponse(BaseModel):
    """Schema for owner response."""
    id: UUID
    email: str
    business_name: str
    category: Optional[str]
    phone: str
    whatsapp: Optional[str]
    address: Optional[str]
    payment_account: Optional[str]
    logo_url: Optional[str]
    plan_id: Optional[UUID]
    status: OwnerStatus
    rejection_reason: Optional[str]
    current_menus: int
    current_items: int
    current_storage_mb: int
    created_at: datetime
    updated_at: datetime
    approved_at: Optional[datetime]
    last_login_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class OwnerWithPlanResponse(OwnerResponse):
    """Schema for owner response with plan details."""
    plan: Optional["PlanResponse"] = None
    
    class Config:
        from_attributes = True


class OwnerTokenResponse(BaseModel):
    """Schema for owner JWT token response."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    owner: OwnerResponse


# Import here to avoid circular imports
from app.schemas.plan import PlanResponse
OwnerWithPlanResponse.model_rebuild()
