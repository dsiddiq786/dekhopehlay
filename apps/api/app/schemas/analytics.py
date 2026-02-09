from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from uuid import UUID
from datetime import datetime


class AnalyticsEventCreate(BaseModel):
    """Schema for creating an analytics event from client."""
    event_type: str
    menu_id: Optional[UUID] = None
    item_id: Optional[UUID] = None
    qr_instance_id: Optional[UUID] = None  # Track which QR instance was scanned
    session_id: Optional[str] = None
    visitor_id: Optional[str] = None  # Will be hashed server-side
    event_metadata: Dict[str, Any] = {}
    screen_width: Optional[int] = None
    screen_height: Optional[int] = None
    timezone: Optional[str] = None
    language: Optional[str] = None
    # Optional precise location (requires consent)
    precise_lat: Optional[float] = None
    precise_lng: Optional[float] = None
    location_consent: bool = False


class AnalyticsEventResponse(BaseModel):
    """Schema for analytics event response."""
    id: UUID
    owner_id: UUID
    menu_id: Optional[UUID]
    item_id: Optional[UUID]
    qr_instance_id: Optional[UUID]
    event_type: str
    session_id: Optional[str]
    visitor_id_hash: Optional[str]
    geo: Dict[str, Any]
    device: Dict[str, Any]
    event_metadata: Dict[str, Any]
    is_bot: str
    created_at: datetime
    
    class Config:
        from_attributes = True


class QRInstanceAnalytics(BaseModel):
    """Schema for per-QR-instance analytics."""
    qr_instance_id: UUID
    label: str
    placement: str
    scan_count: int
    last_scan_at: Optional[datetime]


class AnalyticsTimeSeriesPoint(BaseModel):
    """Schema for time series data point."""
    timestamp: datetime
    value: int


class AnalyticsSummary(BaseModel):
    """Schema for analytics summary stats."""
    total_scans: int
    unique_visitors: int
    total_item_views: int
    total_ar_clicks: int
    ar_conversion_rate: float
    avg_time_on_item_ms: float


class DeviceBreakdown(BaseModel):
    """Schema for device breakdown."""
    device_type: str
    count: int
    percentage: float


class GeoBreakdown(BaseModel):
    """Schema for geo breakdown."""
    location: str
    count: int
    percentage: float


class ItemAnalytics(BaseModel):
    """Schema for per-item analytics."""
    item_id: UUID
    item_name: str
    views: int
    ar_clicks: int
    avg_time_ms: float


class AnalyticsDashboard(BaseModel):
    """Schema for complete analytics dashboard."""
    summary: AnalyticsSummary
    scans_over_time: List[AnalyticsTimeSeriesPoint]
    device_breakdown: List[DeviceBreakdown]
    geo_breakdown: List[GeoBreakdown]
    top_items: List[ItemAnalytics]
    period_start: datetime
    period_end: datetime


class AdminAnalyticsDashboard(AnalyticsDashboard):
    """Schema for admin analytics dashboard."""
    total_owners: int
    active_owners: int
    pending_owners: int
    total_menus: int
    total_items: int
    storage_used_mb: int
