from sqlalchemy import Column, String, Integer, Boolean, DateTime, Text, ForeignKey, Enum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid
from datetime import datetime
import enum


class OwnerStatus(str, enum.Enum):
    """Owner account status."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    SUSPENDED = "suspended"


class Owner(Base):
    """Business owner model."""
    
    __tablename__ = "owners"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Organization (MVP: 1 owner = 1 org, auto-created)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=True, index=True)
    role = Column(String(20), default="owner")  # owner, staff (future multi-user)
    
    # Authentication
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    
    # Business info
    business_name = Column(String(255), nullable=False)
    category = Column(String(100), nullable=True)
    phone = Column(String(50), nullable=False)
    whatsapp = Column(String(50), nullable=True)
    address = Column(Text, nullable=True)
    payment_account = Column(String(100), nullable=True)  # Easypaisa/JazzCash
    logo_url = Column(String(500), nullable=True)
    
    # Plan and usage
    plan_id = Column(UUID(as_uuid=True), ForeignKey("plans.id"), nullable=True)
    current_menus = Column(Integer, default=0)
    current_items = Column(Integer, default=0)
    current_storage_mb = Column(Integer, default=0)
    
    # Status
    status = Column(
        Enum(OwnerStatus, values_callable=lambda obj: [e.value for e in obj]),
        default=OwnerStatus.PENDING,
        nullable=False,
        index=True
    )
    rejection_reason = Column(Text, nullable=True)
    approved_at = Column(DateTime, nullable=True)
    approved_by = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_login_at = Column(DateTime, nullable=True)
    
    # Relationships
    organization = relationship("Organization", back_populates="owners")
    plan = relationship("Plan", back_populates="owners")
    menus = relationship("Menu", back_populates="owner", cascade="all, delete-orphan")
    analytics_events = relationship("AnalyticsEvent", back_populates="owner", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Owner {self.business_name}>"
