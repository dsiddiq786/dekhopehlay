from typing import List, Optional
from uuid import UUID
from datetime import datetime, timedelta
from sqlalchemy import select, func, and_, delete
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.analytics import AnalyticsEvent
from app.repositories.base import BaseRepository


class AnalyticsRepository(BaseRepository[AnalyticsEvent]):
    """Repository for AnalyticsEvent model."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(AnalyticsEvent, session)
    
    async def create_event(self, event_data: dict) -> AnalyticsEvent:
        """Create an analytics event."""
        return await self.create(event_data)
    
    async def bulk_create(self, events: List[dict]) -> int:
        """Bulk create analytics events."""
        db_objects = [AnalyticsEvent(**event) for event in events]
        self.session.add_all(db_objects)
        await self.session.flush()
        return len(db_objects)
    
    async def get_events_by_owner(
        self,
        owner_id: UUID,
        start_date: datetime,
        end_date: datetime,
        event_type: Optional[str] = None,
        skip: int = 0,
        limit: int = 1000
    ) -> List[AnalyticsEvent]:
        """Get events for an owner within a date range."""
        query = select(AnalyticsEvent).where(
            and_(
                AnalyticsEvent.owner_id == owner_id,
                AnalyticsEvent.created_at >= start_date,
                AnalyticsEvent.created_at <= end_date
            )
        )
        
        if event_type:
            query = query.where(AnalyticsEvent.event_type == event_type)
        
        query = query.offset(skip).limit(limit).order_by(AnalyticsEvent.created_at.desc())
        
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def count_events(
        self,
        owner_id: UUID,
        start_date: datetime,
        end_date: datetime,
        event_type: Optional[str] = None
    ) -> int:
        """Count events for an owner."""
        query = select(func.count()).select_from(AnalyticsEvent).where(
            and_(
                AnalyticsEvent.owner_id == owner_id,
                AnalyticsEvent.created_at >= start_date,
                AnalyticsEvent.created_at <= end_date
            )
        )
        
        if event_type:
            query = query.where(AnalyticsEvent.event_type == event_type)
        
        result = await self.session.execute(query)
        return result.scalar() or 0
    
    async def count_unique_visitors(
        self,
        owner_id: UUID,
        start_date: datetime,
        end_date: datetime
    ) -> int:
        """Count unique visitors for an owner."""
        result = await self.session.execute(
            select(func.count(func.distinct(AnalyticsEvent.visitor_id_hash)))
            .where(
                and_(
                    AnalyticsEvent.owner_id == owner_id,
                    AnalyticsEvent.created_at >= start_date,
                    AnalyticsEvent.created_at <= end_date,
                    AnalyticsEvent.visitor_id_hash.isnot(None)
                )
            )
        )
        return result.scalar() or 0
    
    async def get_event_counts_by_type(
        self,
        owner_id: UUID,
        start_date: datetime,
        end_date: datetime
    ) -> dict:
        """Get event counts grouped by type."""
        result = await self.session.execute(
            select(
                AnalyticsEvent.event_type,
                func.count().label('count')
            )
            .where(
                and_(
                    AnalyticsEvent.owner_id == owner_id,
                    AnalyticsEvent.created_at >= start_date,
                    AnalyticsEvent.created_at <= end_date
                )
            )
            .group_by(AnalyticsEvent.event_type)
        )
        return {row.event_type: row.count for row in result}
    
    async def get_device_breakdown(
        self,
        owner_id: UUID,
        start_date: datetime,
        end_date: datetime
    ) -> List[dict]:
        """Get device type breakdown."""
        result = await self.session.execute(
            select(
                func.coalesce(
                    AnalyticsEvent.device['type'].astext,
                    'unknown'
                ).label('device_type'),
                func.count().label('count')
            )
            .where(
                and_(
                    AnalyticsEvent.owner_id == owner_id,
                    AnalyticsEvent.created_at >= start_date,
                    AnalyticsEvent.created_at <= end_date
                )
            )
            .group_by(AnalyticsEvent.device['type'].astext)
        )
        return [{"device_type": row.device_type, "count": row.count} for row in result]
    
    async def get_geo_breakdown(
        self,
        owner_id: UUID,
        start_date: datetime,
        end_date: datetime
    ) -> List[dict]:
        """Get geographic breakdown by city."""
        result = await self.session.execute(
            select(
                func.coalesce(
                    AnalyticsEvent.geo['city'].astext,
                    'Unknown'
                ).label('city'),
                func.count().label('count')
            )
            .where(
                and_(
                    AnalyticsEvent.owner_id == owner_id,
                    AnalyticsEvent.created_at >= start_date,
                    AnalyticsEvent.created_at <= end_date
                )
            )
            .group_by(AnalyticsEvent.geo['city'].astext)
            .order_by(func.count().desc())
            .limit(10)
        )
        return [{"city": row.city, "count": row.count} for row in result]
    
    async def get_time_series(
        self,
        owner_id: UUID,
        start_date: datetime,
        end_date: datetime,
        event_type: str = "qr_scan",
        interval: str = "day"
    ) -> List[dict]:
        """Get time series data for events."""
        if interval == "hour":
            trunc_func = func.date_trunc('hour', AnalyticsEvent.created_at)
        else:
            trunc_func = func.date_trunc('day', AnalyticsEvent.created_at)
        
        result = await self.session.execute(
            select(
                trunc_func.label('timestamp'),
                func.count().label('count')
            )
            .where(
                and_(
                    AnalyticsEvent.owner_id == owner_id,
                    AnalyticsEvent.event_type == event_type,
                    AnalyticsEvent.created_at >= start_date,
                    AnalyticsEvent.created_at <= end_date
                )
            )
            .group_by(trunc_func)
            .order_by(trunc_func)
        )
        return [{"timestamp": row.timestamp, "count": row.count} for row in result]
    
    async def get_top_items(
        self,
        owner_id: UUID,
        start_date: datetime,
        end_date: datetime,
        limit: int = 10
    ) -> List[dict]:
        """Get top viewed items."""
        result = await self.session.execute(
            select(
                AnalyticsEvent.item_id,
                func.count().label('views')
            )
            .where(
                and_(
                    AnalyticsEvent.owner_id == owner_id,
                    AnalyticsEvent.event_type == 'item_view',
                    AnalyticsEvent.item_id.isnot(None),
                    AnalyticsEvent.created_at >= start_date,
                    AnalyticsEvent.created_at <= end_date
                )
            )
            .group_by(AnalyticsEvent.item_id)
            .order_by(func.count().desc())
            .limit(limit)
        )
        return [{"item_id": row.item_id, "views": row.views} for row in result]
    
    async def delete_old_events(
        self,
        owner_id: UUID,
        retention_days: int
    ) -> int:
        """Delete events older than retention period."""
        cutoff_date = datetime.utcnow() - timedelta(days=retention_days)
        
        result = await self.session.execute(
            delete(AnalyticsEvent)
            .where(
                and_(
                    AnalyticsEvent.owner_id == owner_id,
                    AnalyticsEvent.created_at < cutoff_date
                )
            )
        )
        await self.session.flush()
        return result.rowcount
    
    async def get_global_stats(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> dict:
        """Get global statistics (for admin dashboard)."""
        total_events = await self.session.execute(
            select(func.count())
            .select_from(AnalyticsEvent)
            .where(
                and_(
                    AnalyticsEvent.created_at >= start_date,
                    AnalyticsEvent.created_at <= end_date
                )
            )
        )
        
        unique_visitors = await self.session.execute(
            select(func.count(func.distinct(AnalyticsEvent.visitor_id_hash)))
            .where(
                and_(
                    AnalyticsEvent.created_at >= start_date,
                    AnalyticsEvent.created_at <= end_date,
                    AnalyticsEvent.visitor_id_hash.isnot(None)
                )
            )
        )
        
        return {
            "total_events": total_events.scalar() or 0,
            "unique_visitors": unique_visitors.scalar() or 0
        }
