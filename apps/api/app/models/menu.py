from sqlalchemy import Column, String, Boolean, DateTime, Text, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid
from datetime import datetime


class Menu(Base):
    """Menu model belonging to an owner."""
    
    __tablename__ = "menus"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("owners.id"), nullable=False, index=True)
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=True, index=True)
    
    # Menu info
    name = Column(String(255), nullable=False)
    slug = Column(String(100), nullable=False, index=True)
    description = Column(Text, nullable=True)
    
    # QR Code (legacy - kept for backward compatibility, new QRs go to qr_instances)
    qr_code_url = Column(String(500), nullable=True)
    qr_code_pdf_url = Column(String(500), nullable=True)
    
    # Status
    is_active = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    organization = relationship("Organization", back_populates="menus")
    owner = relationship("Owner", back_populates="menus")
    items = relationship("Item", back_populates="menu", cascade="all, delete-orphan")
    qr_instances = relationship("QRInstance", back_populates="menu", cascade="all, delete-orphan")
    analytics_events = relationship("AnalyticsEvent", back_populates="menu", cascade="all, delete-orphan")
    
    # Constraints
    __table_args__ = (
        UniqueConstraint('owner_id', 'slug', name='uq_menu_owner_slug'),
    )
    
    def __repr__(self):
        return f"<Menu {self.name}>"
