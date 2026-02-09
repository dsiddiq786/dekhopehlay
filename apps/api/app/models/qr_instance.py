"""QR Instance model for tracking individual QR placements."""
from sqlalchemy import Column, String, Integer, Boolean, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid
from datetime import datetime


class QRInstance(Base):
    """Individual QR code placement (Table 5, Wall Poster, etc.).
    
    Each QR instance has a unique signed token for tracking.
    Enables answering: "Which QR got the most scans?"
    """
    
    __tablename__ = "qr_instances"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    menu_id = Column(UUID(as_uuid=True), ForeignKey("menus.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Identification
    label = Column(String(100), nullable=False)  # "Table 5", "Counter", "Takeaway Box"
    placement = Column(String(50), nullable=False, default="table_tent")  # table_tent, wall_poster, sticker, packaging
    
    # Style (V2: template selection)
    qr_style = Column(JSONB, default=dict)  # {template_id, brand_color, logo_url}
    
    # Token for tracking (signed with HMAC or JWT)
    signed_token = Column(String(500), nullable=False, unique=True, index=True)
    
    # Generated QR assets
    qr_image_url = Column(String(500), nullable=True)
    qr_pdf_url = Column(String(500), nullable=True)
    
    # Analytics
    scan_count = Column(Integer, default=0)
    last_scan_at = Column(DateTime, nullable=True)
    
    # Status
    is_active = Column(Boolean, default=True)
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Relationships
    menu = relationship("Menu", back_populates="qr_instances")
    analytics_events = relationship("AnalyticsEvent", back_populates="qr_instance")
    
    def __repr__(self):
        return f"<QRInstance {self.label} for Menu {self.menu_id}>"
