from typing import List, Optional, Dict, Any
from uuid import UUID
from datetime import datetime, timedelta
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import Request
from user_agents import parse as parse_ua

from app.core.security import hash_ip, hash_visitor_id
from app.core.redis import RedisQueue, get_redis
from app.repositories.analytics import AnalyticsRepository
from app.repositories.owner import OwnerRepository
from app.repositories.menu import MenuRepository
from app.repositories.item import ItemRepository
from app.schemas.analytics import (
    AnalyticsEventCreate,
    AnalyticsDashboard,
    AnalyticsSummary,
    DeviceBreakdown,
    GeoBreakdown,
    ItemAnalytics,
    AnalyticsTimeSeriesPoint,
)


# Known bot patterns
BOT_PATTERNS = [
    "bot", "crawler", "spider", "scraper", "curl", "wget",
    "python-requests", "go-http-client", "java", "axios",
    "googlebot", "bingbot", "yandex", "baidu", "duckduck"
]


class AnalyticsService:
    """Service for analytics event tracking and dashboards."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.analytics_repo = AnalyticsRepository(session)
        self.owner_repo = OwnerRepository(session)
        self.menu_repo = MenuRepository(session)
        self.item_repo = ItemRepository(session)
    
    def _detect_bot(self, user_agent: str) -> str:
        """Detect if request is from a bot."""
        ua_lower = user_agent.lower() if user_agent else ""
        
        for pattern in BOT_PATTERNS:
            if pattern in ua_lower:
                return "yes"
        
        # Check for missing or suspicious UA
        if not user_agent or len(user_agent) < 10:
            return "maybe"
        
        return "no"
    
    def _parse_user_agent(self, user_agent: str) -> Dict[str, Any]:
        """Parse user agent string."""
        if not user_agent:
            return {"type": "unknown", "os": "unknown", "browser": "unknown"}
        
        try:
            ua = parse_ua(user_agent)
            
            # Determine device type
            if ua.is_mobile:
                device_type = "mobile"
            elif ua.is_tablet:
                device_type = "tablet"
            elif ua.is_pc:
                device_type = "desktop"
            else:
                device_type = "other"
            
            return {
                "type": device_type,
                "os": f"{ua.os.family} {ua.os.version_string}".strip(),
                "browser": f"{ua.browser.family} {ua.browser.version_string}".strip(),
                "is_mobile": ua.is_mobile,
                "is_tablet": ua.is_tablet,
            }
        except Exception:
            return {"type": "unknown", "os": "unknown", "browser": "unknown"}
    
    async def _get_geo_from_ip(self, ip: str) -> Dict[str, Any]:
        """Get coarse geo data from IP address."""
        # In production, use MaxMind GeoIP2 or similar service
        # For MVP, return placeholder
        return {
            "country": "PK",
            "region": "Unknown",
            "city": "Unknown",
        }
    
    async def track_event(
        self,
        event_data: AnalyticsEventCreate,
        request: Request,
        owner_id: UUID
    ) -> None:
        """Track an analytics event."""
        # Get client IP
        client_ip = request.client.host if request.client else "unknown"
        forwarded_for = request.headers.get("x-forwarded-for")
        if forwarded_for:
            client_ip = forwarded_for.split(",")[0].strip()
        
        # Get user agent
        user_agent = request.headers.get("user-agent", "")
        
        # Parse device info
        device_info = self._parse_user_agent(user_agent)
        
        # Detect bot
        is_bot = self._detect_bot(user_agent)
        
        # Get geo data
        geo_data = await self._get_geo_from_ip(client_ip)
        
        # Hash sensitive data
        ip_hash = hash_ip(client_ip)
        visitor_hash = hash_visitor_id(event_data.visitor_id) if event_data.visitor_id else None
        
        # Build metadata
        metadata = event_data.event_metadata.copy() if event_data.event_metadata else {}
        if event_data.screen_width:
            metadata["screen_width"] = event_data.screen_width
        if event_data.screen_height:
            metadata["screen_height"] = event_data.screen_height
        if event_data.timezone:
            metadata["timezone"] = event_data.timezone
        if event_data.language:
            metadata["language"] = event_data.language
        
        # Handle precise location (only if consent given)
        precise_location = None
        location_consent = "no"
        if event_data.location_consent and event_data.precise_lat and event_data.precise_lng:
            precise_location = {
                "lat": event_data.precise_lat,
                "lng": event_data.precise_lng,
            }
            location_consent = "yes"
        
        # Create event record
        event_record = {
            "owner_id": owner_id,
            "menu_id": event_data.menu_id,
            "item_id": event_data.item_id,
            "qr_instance_id": event_data.qr_instance_id,  # Track which QR was scanned
            "event_type": event_data.event_type,
            "session_id": event_data.session_id,
            "visitor_id_hash": visitor_hash,
            "ip_hash": ip_hash,
            "geo": geo_data,
            "device": device_info,
            "event_metadata": metadata,
            "is_bot": is_bot,
            "precise_location": precise_location,
            "location_consent": location_consent,
        }
        
        # Try to queue for batch insert, fallback to direct insert
        try:
            redis = await get_redis()
            queue = RedisQueue(redis)
            queue.QUEUE_NAME = "armenu:analytics"
            await queue.enqueue("analytics_event", event_record)
        except Exception:
            # Direct insert if queue fails
            await self.analytics_repo.create_event(event_record)
    
    async def get_owner_dashboard(
        self,
        owner_id: UUID,
        days: int = 30
    ) -> AnalyticsDashboard:
        """Get analytics dashboard for an owner."""
        end_date = datetime.utcnow()
        start_date = end_date - timedelta(days=days)
        
        # Get event counts by type
        event_counts = await self.analytics_repo.get_event_counts_by_type(
            owner_id, start_date, end_date
        )
        
        # Get unique visitors
        unique_visitors = await self.analytics_repo.count_unique_visitors(
            owner_id, start_date, end_date
        )
        
        # Calculate summary
        total_scans = event_counts.get("qr_scan", 0)
        total_item_views = event_counts.get("item_view", 0)
        total_ar_clicks = event_counts.get("ar_click", 0)
        
        ar_conversion = 0.0
        if total_item_views > 0:
            ar_conversion = (total_ar_clicks / total_item_views) * 100
        
        summary = AnalyticsSummary(
            total_scans=total_scans,
            unique_visitors=unique_visitors,
            total_item_views=total_item_views,
            total_ar_clicks=total_ar_clicks,
            ar_conversion_rate=round(ar_conversion, 2),
            avg_time_on_item_ms=0,  # TODO: Calculate from time_on_item events
        )
        
        # Get time series
        time_series_raw = await self.analytics_repo.get_time_series(
            owner_id, start_date, end_date, "qr_scan"
        )
        scans_over_time = [
            AnalyticsTimeSeriesPoint(timestamp=ts["timestamp"], value=ts["count"])
            for ts in time_series_raw
        ]
        
        # Get device breakdown
        device_raw = await self.analytics_repo.get_device_breakdown(
            owner_id, start_date, end_date
        )
        total_events = sum(d["count"] for d in device_raw) or 1
        device_breakdown = [
            DeviceBreakdown(
                device_type=d["device_type"],
                count=d["count"],
                percentage=round((d["count"] / total_events) * 100, 1)
            )
            for d in device_raw
        ]
        
        # Get geo breakdown
        geo_raw = await self.analytics_repo.get_geo_breakdown(
            owner_id, start_date, end_date
        )
        geo_breakdown = [
            GeoBreakdown(
                location=g["city"],
                count=g["count"],
                percentage=round((g["count"] / total_events) * 100, 1)
            )
            for g in geo_raw
        ]
        
        # Get top items
        top_items_raw = await self.analytics_repo.get_top_items(
            owner_id, start_date, end_date
        )
        top_items = []
        for item_data in top_items_raw:
            item = await self.item_repo.get_by_id(item_data["item_id"])
            if item:
                top_items.append(ItemAnalytics(
                    item_id=item.id,
                    item_name=item.name,
                    views=item_data["views"],
                    ar_clicks=0,  # TODO: Calculate
                    avg_time_ms=0,  # TODO: Calculate
                ))
        
        return AnalyticsDashboard(
            summary=summary,
            scans_over_time=scans_over_time,
            device_breakdown=device_breakdown,
            geo_breakdown=geo_breakdown,
            top_items=top_items,
            period_start=start_date,
            period_end=end_date,
        )
    
    async def cleanup_old_events(
        self,
        owner_id: UUID,
        retention_days: int
    ) -> int:
        """Delete events older than retention period."""
        return await self.analytics_repo.delete_old_events(owner_id, retention_days)
