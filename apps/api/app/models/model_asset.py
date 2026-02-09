"""ModelAsset model for 3D model metadata and normalization."""
from sqlalchemy import Column, String, Integer, Boolean, DateTime, Float, Text, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid
from datetime import datetime


class ModelAsset(Base):
    """3D model asset with normalization metadata.
    
    CRITICAL for AR: Stores bounding box, scale factor, and camera framing
    hints to ensure models never appear too large or overlap in AR view.
    """
    
    __tablename__ = "model_assets"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    item_id = Column(UUID(as_uuid=True), ForeignKey("items.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Source tracking
    source = Column(String(20), nullable=False, default="generated")  # generated | uploaded
    provider = Column(String(20), nullable=True)  # tripo | meshy | manual
    task_id = Column(String(100), nullable=True)  # External API task ID
    
    # Status
    status = Column(String(20), default="pending", index=True)  # pending | processing | completed | failed
    progress = Column(Integer, default=0)  # 0-100
    error_message = Column(Text, nullable=True)
    
    # Quality metrics
    quality_score = Column(Integer, nullable=True)  # 0-100, computed post-generation
    quality_flags = Column(JSONB, default=list)  # [missing_textures, extreme_bbox, etc.]
    
    # Storage
    s3_key = Column(String(500), nullable=True)
    url = Column(String(500), nullable=True)
    size_bytes = Column(Integer, default=0)
    poly_count = Column(Integer, nullable=True)
    has_pbr_textures = Column(Boolean, default=False)
    
    # ========================================
    # NORMALIZATION METADATA (CRITICAL FOR AR)
    # ========================================
    
    # Bounding box in meters (computed from GLB)
    bbox_width = Column(Float, nullable=True)
    bbox_height = Column(Float, nullable=True)
    bbox_depth = Column(Float, nullable=True)
    
    # Scale factor applied to normalize (target_size / actual_size)
    scale_factor = Column(Float, default=1.0)
    
    # Pivot offset to recenter model
    pivot_offset = Column(JSONB, default={"x": 0, "y": 0, "z": 0})
    
    # ========================================
    # VIEWER FRAMING HINTS (CRITICAL FOR AR)
    # ========================================
    
    # Camera orbit: "theta phi radius" - initial viewing angle
    # Default: front view, slightly above, at 105% of model size
    camera_orbit = Column(String(100), default="0deg 75deg 105%")
    
    # Camera target: where camera looks at
    camera_target = Column(String(100), default="auto auto auto")
    
    # Camera orbit limits (optional, for restricting user rotation)
    min_camera_orbit = Column(String(100), nullable=True)
    max_camera_orbit = Column(String(100), nullable=True)
    
    # Field of view
    field_of_view = Column(String(20), default="30deg")
    
    # AR-specific settings
    ar_scale = Column(String(20), default="fixed")  # fixed | auto
    ar_placement = Column(String(20), default="floor")  # floor | wall
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    item = relationship("Item", back_populates="model_assets")
    
    def __repr__(self):
        return f"<ModelAsset {self.status} for Item {self.item_id}>"
    
    # Category-based target sizes in meters (diameter/width)
    CATEGORY_TARGET_SIZES = {
        "burger": 0.12,       # 12cm
        "sandwich": 0.15,     # 15cm
        "pizza": 0.30,        # 30cm
        "biryani": 0.25,      # 25cm plate
        "rice": 0.22,         # 22cm
        "curry": 0.20,        # 20cm bowl
        "drink": 0.08,        # 8cm glass
        "dessert": 0.12,      # 12cm
        "appetizer": 0.15,    # 15cm
        "soup": 0.15,         # 15cm bowl
        "salad": 0.20,        # 20cm
        "steak": 0.25,        # 25cm plate
        "pasta": 0.22,        # 22cm
        "noodles": 0.22,      # 22cm
        "default": 0.20,      # 20cm fallback
    }
    
    @classmethod
    def get_target_size(cls, category: str | None) -> float:
        """Get target size in meters for a category."""
        if not category:
            return cls.CATEGORY_TARGET_SIZES["default"]
        
        category_lower = category.lower()
        
        # Check for partial matches
        for key, size in cls.CATEGORY_TARGET_SIZES.items():
            if key in category_lower or category_lower in key:
                return size
        
        return cls.CATEGORY_TARGET_SIZES["default"]
    
    @property
    def is_ready(self) -> bool:
        """Check if model is ready for display."""
        return self.status == "completed" and self.url is not None
    
    @property
    def bbox_max_dimension(self) -> float | None:
        """Get the largest dimension of the bounding box."""
        dims = [d for d in [self.bbox_width, self.bbox_height, self.bbox_depth] if d is not None]
        return max(dims) if dims else None
