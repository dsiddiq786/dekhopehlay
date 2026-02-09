"""Organization model for multi-tenant support."""
from sqlalchemy import Column, String, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid
from datetime import datetime


class Organization(Base):
    """Organization - groups owners and resources.
    
    MVP: 1 owner = 1 organization (auto-created on approval)
    Future: Multi-branch support with multiple owners per org
    """
    
    __tablename__ = "organizations"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String(255), nullable=False)
    
    # Taxonomy
    domain_id = Column(UUID(as_uuid=True), ForeignKey("domains.id"), nullable=True)
    business_type_id = Column(UUID(as_uuid=True), ForeignKey("business_types.id"), nullable=True)
    
    # Branding
    logo_url = Column(String(500), nullable=True)
    
    # Settings (theme colors, preferences, etc.)
    settings = Column(JSONB, default=dict)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    domain = relationship("Domain", back_populates="organizations")
    business_type = relationship("BusinessType", back_populates="organizations")
    owners = relationship("Owner", back_populates="organization")
    menus = relationship("Menu", back_populates="organization")
    
    def __repr__(self):
        return f"<Organization {self.name}>"
