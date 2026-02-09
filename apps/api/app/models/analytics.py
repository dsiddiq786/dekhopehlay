from sqlalchemy import Column, String, DateTime, ForeignKey, Index
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import relationship
from app.core.database import Base
import uuid
from datetime import datetime


class AnalyticsEvent(Base):
    """Analytics event model for tracking user interactions."""
    
    __tablename__ = "analytics_events"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # References
    org_id = Column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=True, index=True)
    owner_id = Column(UUID(as_uuid=True), ForeignKey("owners.id"), nullable=False, index=True)
    menu_id = Column(UUID(as_uuid=True), ForeignKey("menus.id"), nullable=True, index=True)
    item_id = Column(UUID(as_uuid=True), ForeignKey("items.id"), nullable=True, index=True)
    qr_instance_id = Column(UUID(as_uuid=True), ForeignKey("qr_instances.id", ondelete="SET NULL"), nullable=True, index=True)
    
    # Event info
    event_type = Column(String(50), nullable=False, index=True)
    # Event types: qr_scan, menu_view, item_view, model_load_start, 
    # model_load_success, model_load_fail, ar_click, ar_placed, time_on_item, scroll_depth
    
    # Session tracking
    session_id = Column(String(64), nullable=True, index=True)
    visitor_id_hash = Column(String(64), nullable=True, index=True)
    
    # Privacy-preserving data
    ip_hash = Column(String(64), nullable=True)
    
    # Geo data (coarse, from IP)
    geo = Column(JSONB, default=dict)  # {"country": "PK", "region": "Punjab", "city": "Lahore"}
    
    # Device data (from user-agent)
    device = Column(JSONB, default=dict)  # {"type": "mobile", "os": "iOS", "browser": "Safari"}
    
    # Additional metadata
    event_metadata = Column(JSONB, default=dict)  # {"load_time_ms": 1500, "duration_ms": 30000, etc.}
    
    # Bot detection
    is_bot = Column(String(10), default="no")  # yes, no, maybe
    
    # Optional precise location (requires consent)
    precise_location = Column(JSONB, nullable=True)  # {"lat": 31.5204, "lng": 74.3587}
    location_consent = Column(String(10), default="no")  # yes, no
    
    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow, index=True)
    
    # Relationships
    owner = relationship("Owner", back_populates="analytics_events")
    menu = relationship("Menu", back_populates="analytics_events")
    item = relationship("Item", back_populates="analytics_events")
    qr_instance = relationship("QRInstance", back_populates="analytics_events")
    
    # Indexes for common queries
    __table_args__ = (
        Index('ix_analytics_menu_ts', 'menu_id', 'created_at'),
        Index('ix_analytics_item_ts', 'item_id', 'created_at'),
        Index('ix_analytics_owner_type_ts', 'owner_id', 'event_type', 'created_at'),
    )
    
    def __repr__(self):
        return f"<AnalyticsEvent {self.event_type}>"
