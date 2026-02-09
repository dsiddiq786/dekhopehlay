"""PhotoSet model for item photos (single or multiple)."""
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid
from datetime import datetime


class PhotoSet(Base):
    """Collection of photos for an item.
    
    Supports two modes:
    - quick: Single photo (default, fast)
    - hq: Multiple photos (better 3D quality)
    
    Photos can be preprocessed (crop, denoise, super-res) before 3D generation.
    """
    
    __tablename__ = "photo_sets"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    item_id = Column(UUID(as_uuid=True), ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Mode
    mode = Column(String(20), nullable=False, default="quick")  # quick | hq
    
    # Original photos
    # Format: [{url, s3_key, angle_label, order}]
    photos = Column(JSONB, default=list)
    primary_photo_index = Column(Integer, default=0)
    
    # Preprocessing status
    preprocessing_status = Column(String(20), default="pending")  # pending | processing | completed | skipped
    
    # Enhanced photos (after preprocessing)
    # Format: [{url, s3_key, enhancements_applied: [crop, denoise, sharpen, superres]}]
    enhanced_photos = Column(JSONB, default=list)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    item = relationship("Item", back_populates="photo_sets")
    
    def __repr__(self):
        return f"<PhotoSet {self.mode} for Item {self.item_id}>"
    
    @property
    def photo_count(self) -> int:
        """Number of photos in this set."""
        return len(self.photos) if self.photos else 0
    
    @property
    def primary_photo_url(self) -> str | None:
        """URL of the primary photo."""
        if self.photos and len(self.photos) > self.primary_photo_index:
            return self.photos[self.primary_photo_index].get("url")
        return None
