"""Domain and BusinessType models for taxonomy."""
from sqlalchemy import Column, String, Integer, Boolean, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid
from datetime import datetime


class Domain(Base):
    """Domain taxonomy (Food & Beverage, Fashion, Retail)."""
    
    __tablename__ = "domains"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(100), unique=True, nullable=False)
    icon = Column(String(50), nullable=True)  # lucide icon name
    sort_order = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    business_types = relationship("BusinessType", back_populates="domain", cascade="all, delete-orphan")
    organizations = relationship("Organization", back_populates="domain")
    
    def __repr__(self):
        return f"<Domain {self.name}>"


class BusinessType(Base):
    """Business type within a domain (Restaurant, Cafe, etc.)."""
    
    __tablename__ = "business_types"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    domain_id = Column(UUID(as_uuid=True), ForeignKey("domains.id"), nullable=False, index=True)
    name = Column(String(100), nullable=False)
    sort_order = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # Relationships
    domain = relationship("Domain", back_populates="business_types")
    organizations = relationship("Organization", back_populates="business_type")
    
    def __repr__(self):
        return f"<BusinessType {self.name}>"
