from sqlalchemy import Column, String, Boolean, DateTime, Text, ForeignKey, Integer, Numeric
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid
from datetime import datetime


class Item(Base):
    """Menu item model with 3D model support."""
    
    __tablename__ = "items"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    menu_id = Column(UUID(as_uuid=True), ForeignKey("menus.id"), nullable=False, index=True)
    
    # Basic info
    name = Column(String(255), nullable=False)
    description = Column(Text, nullable=True)
    price_pkr = Column(Numeric(10, 2), nullable=False)
    
    # Categorization
    tags = Column(JSONB, default=list)  # ["spicy", "vegetarian", etc.]
    specs = Column(JSONB, default=dict)  # {"size": "large", "calories": 500, etc.}
    
    # Media - Poster (required)
    poster_url = Column(String(500), nullable=False)
    poster_s3_key = Column(String(500), nullable=True)
    
    # Media - 3D Model (auto-generated from image)
    model_url = Column(String(500), nullable=True)  # Generated 3D model URL
    model_s3_key = Column(String(500), nullable=True)
    model_url_lod_med = Column(String(500), nullable=True)  # Medium LOD
    model_url_lod_low = Column(String(500), nullable=True)  # Low LOD for mobile
    model_size_bytes = Column(Integer, default=0)
    model_processing_status = Column(String(50), default="pending")  # pending, processing, completed, failed
    
    # 3D Generation tracking
    model_generation_task_id = Column(String(100), nullable=True)  # External API task ID
    model_generation_provider = Column(String(50), nullable=True)  # meshy, tripo, etc.
    model_generation_progress = Column(Integer, default=0)  # 0-100
    model_generation_error = Column(Text, nullable=True)  # Error message if failed
    
    # Display
    sort_order = Column(Integer, default=0)
    is_active = Column(Boolean, default=True)
    is_featured = Column(Boolean, default=False)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    menu = relationship("Menu", back_populates="items")
    assets = relationship("Asset", back_populates="item", cascade="all, delete-orphan")
    analytics_events = relationship("AnalyticsEvent", back_populates="item", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<Item {self.name}>"
