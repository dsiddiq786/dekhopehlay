from uuid import UUID
from fastapi import APIRouter, Depends, Request, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.redis import RateLimiter, get_redis
from app.services.analytics import AnalyticsService
from app.repositories.menu import MenuRepository
from app.schemas.analytics import AnalyticsEventCreate

router = APIRouter()


@router.post("/events")
async def track_event(
    event_data: AnalyticsEventCreate,
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """
    Track an analytics event from the public menu.
    This endpoint is rate limited and doesn't require authentication.
    """
    # Rate limiting
    try:
        redis = await get_redis()
        rate_limiter = RateLimiter(redis)
        
        # Use IP as rate limit key
        client_ip = request.client.host if request.client else "unknown"
        is_allowed, remaining = await rate_limiter.is_allowed(
            f"analytics:{client_ip}",
            max_requests=100,
            window_seconds=60
        )
        
        if not is_allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded"
            )
    except HTTPException:
        raise
    except Exception:
        pass  # Skip rate limiting if Redis is down
    
    # Validate event type
    valid_event_types = {
        "qr_scan", "menu_view", "item_view",
        "model_load_start", "model_load_success", "model_load_fail",
        "ar_click", "time_on_item", "scroll_depth"
    }
    
    if event_data.event_type not in valid_event_types:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid event type. Valid types: {', '.join(valid_event_types)}"
        )
    
    # Get owner_id from menu_id
    if not event_data.menu_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="menu_id is required"
        )
    
    menu_repo = MenuRepository(db)
    menu = await menu_repo.get_by_id(event_data.menu_id)
    
    if not menu:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Menu not found"
        )
    
    # Track event
    analytics_service = AnalyticsService(db)
    await analytics_service.track_event(event_data, request, menu.owner_id)
    
    return {"status": "ok"}


@router.post("/events/batch")
async def track_events_batch(
    events: list[AnalyticsEventCreate],
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """
    Track multiple analytics events in a single request.
    Limited to 50 events per batch.
    """
    if len(events) > 50:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Maximum 50 events per batch"
        )
    
    # Rate limiting
    try:
        redis = await get_redis()
        rate_limiter = RateLimiter(redis)
        
        client_ip = request.client.host if request.client else "unknown"
        is_allowed, remaining = await rate_limiter.is_allowed(
            f"analytics_batch:{client_ip}",
            max_requests=20,
            window_seconds=60
        )
        
        if not is_allowed:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded"
            )
    except HTTPException:
        raise
    except Exception:
        pass
    
    menu_repo = MenuRepository(db)
    analytics_service = AnalyticsService(db)
    
    processed = 0
    for event_data in events:
        try:
            if not event_data.menu_id:
                continue
            
            menu = await menu_repo.get_by_id(event_data.menu_id)
            if not menu:
                continue
            
            await analytics_service.track_event(event_data, request, menu.owner_id)
            processed += 1
        except Exception:
            continue
    
    return {"status": "ok", "processed": processed}
