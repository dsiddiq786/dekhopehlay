from sqlalchemy import Column, String, DateTime, Integer, ForeignKey, Enum
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid
from datetime import datetime
import enum


class AssetType(str, enum.Enum):
    """Asset type enumeration."""
    POSTER = "poster"
    MODEL_HIGH = "model_high"
    MODEL_MED = "model_med"
    MODEL_LOW = "model_low"
    LOGO = "logo"
    QR_CODE = "qr_code"
    QR_PDF = "qr_pdf"


class Asset(Base):
    """Asset model for S3 file references."""
    
    __tablename__ = "assets"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    item_id = Column(UUID(as_uuid=True), ForeignKey("items.id"), nullable=True, index=True)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("owners.id"), nullable=True, index=True)
    menu_id = Column(UUID(as_uuid=True), ForeignKey("menus.id"), nullable=True, index=True)
    
    # Asset info
    asset_type = Column(Enum(AssetType), nullable=False)
    filename = Column(String(255), nullable=False)
    s3_key = Column(String(500), nullable=False, unique=True)
    url = Column(String(500), nullable=False)
    
    # File metadata
    size_bytes = Column(Integer, default=0)
    mime_type = Column(String(100), nullable=True)
    
    # Processing status
    status = Column(String(50), default="uploaded")  # uploaded, processing, completed, failed
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    item = relationship("Item", back_populates="assets")
    
    def __repr__(self):
        return f"<Asset {self.filename}>"
