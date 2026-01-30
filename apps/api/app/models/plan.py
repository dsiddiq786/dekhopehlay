from sqlalchemy import Column, String, Integer, Boolean, DateTime, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid
from datetime import datetime


class Plan(Base):
    """Subscription plan model with entitlements."""
    
    __tablename__ = "plans"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(Text, nullable=True)
    
    # Entitlements
    max_menus = Column(Integer, nullable=False, default=2)
    max_items_total = Column(Integer, nullable=False, default=20)
    max_storage_mb = Column(Integer, nullable=False, default=500)
    max_model_size_mb = Column(Integer, nullable=False, default=10)
    analytics_retention_days = Column(Integer, nullable=False, default=30)
    model_quality_tier = Column(String(50), nullable=False, default="standard")
    
    # Pricing (for display, actual billing separate)
    price_pkr = Column(Integer, nullable=True, default=0)
    
    # Status
    is_active = Column(Boolean, default=True)
    is_default = Column(Boolean, default=False)
    sort_order = Column(Integer, default=0)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    owners = relationship("Owner", back_populates="plan")
    
    def __repr__(self):
        return f"<Plan {self.name}>"
