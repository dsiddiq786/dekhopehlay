import pytest
from uuid import uuid4
from datetime import datetime, timedelta

from app.services.analytics import AnalyticsService
from app.models.menu import Menu
from app.models.item import Item
from app.models.analytics import AnalyticsEvent


@pytest.fixture
async def test_menu(db_session, test_owner):
    """Create a test menu."""
    menu = Menu(
        id=uuid4(),
        owner_id=test_owner.id,
        name="Test Menu",
        slug="test-menu",
        is_active=True,
    )
    db_session.add(menu)
    await db_session.commit()
    await db_session.refresh(menu)
    return menu


@pytest.fixture
async def test_item(db_session, test_menu):
    """Create a test item."""
    item = Item(
        id=uuid4(),
        menu_id=test_menu.id,
        name="Test Item",
        price_pkr=500.00,
        poster_url="http://example.com/poster.jpg",
        model_url="http://example.com/model.glb",
        is_active=True,
    )
    db_session.add(item)
    await db_session.commit()
    await db_session.refresh(item)
    return item


@pytest.fixture
async def sample_events(db_session, test_owner, test_menu, test_item):
    """Create sample analytics events."""
    events = []
    base_time = datetime.utcnow()
    
    for i in range(10):
        event = AnalyticsEvent(
            id=uuid4(),
            owner_id=test_owner.id,
            menu_id=test_menu.id,
            item_id=test_item.id if i % 2 == 0 else None,
            event_type="qr_scan" if i < 5 else "item_view",
            session_id=f"session_{i}",
            visitor_id_hash=f"visitor_{i % 3}",
            ip_hash="hashed_ip",
            geo={"country": "PK", "city": "Lahore"},
            device={"type": "mobile", "os": "iOS", "browser": "Safari"},
            is_bot="no",
            created_at=base_time - timedelta(hours=i),
        )
        events.append(event)
        db_session.add(event)
    
    await db_session.commit()
    return events


@pytest.mark.asyncio
async def test_analytics_dashboard_summary(db_session, test_owner, sample_events):
    """Test analytics dashboard returns correct summary."""
    service = AnalyticsService(db_session)
    
    dashboard = await service.get_owner_dashboard(test_owner.id, days=7)
    
    assert dashboard.summary.total_scans == 5  # 5 qr_scan events
    assert dashboard.summary.unique_visitors == 3  # 3 unique visitor hashes
    assert dashboard.summary.total_item_views == 5  # 5 item_view events


@pytest.mark.asyncio
async def test_analytics_device_breakdown(db_session, test_owner, sample_events):
    """Test device breakdown calculation."""
    service = AnalyticsService(db_session)
    
    dashboard = await service.get_owner_dashboard(test_owner.id, days=7)
    
    # All events are mobile in our sample
    mobile_breakdown = next(
        (d for d in dashboard.device_breakdown if d.device_type == "mobile"),
        None
    )
    assert mobile_breakdown is not None
    assert mobile_breakdown.count == 10


@pytest.mark.asyncio
async def test_analytics_geo_breakdown(db_session, test_owner, sample_events):
    """Test geo breakdown calculation."""
    service = AnalyticsService(db_session)
    
    dashboard = await service.get_owner_dashboard(test_owner.id, days=7)
    
    # All events are from Lahore in our sample
    lahore_breakdown = next(
        (g for g in dashboard.geo_breakdown if g.location == "Lahore"),
        None
    )
    assert lahore_breakdown is not None
    assert lahore_breakdown.count == 10


@pytest.mark.asyncio
async def test_analytics_cleanup(db_session, test_owner, sample_events):
    """Test old events cleanup."""
    service = AnalyticsService(db_session)
    
    # All our events are within 7 days, so cleanup with 30 days retention
    # should not delete anything
    deleted = await service.cleanup_old_events(test_owner.id, retention_days=30)
    assert deleted == 0
    
    # Cleanup with 0 days retention should delete all
    deleted = await service.cleanup_old_events(test_owner.id, retention_days=0)
    assert deleted == 10


@pytest.mark.asyncio
async def test_bot_detection():
    """Test bot detection logic."""
    from app.services.analytics import AnalyticsService
    
    service = AnalyticsService.__new__(AnalyticsService)
    
    # Known bots
    assert service._detect_bot("Googlebot/2.1") == "yes"
    assert service._detect_bot("Mozilla/5.0 (compatible; bingbot/2.0)") == "yes"
    assert service._detect_bot("python-requests/2.28.0") == "yes"
    
    # Normal browsers
    assert service._detect_bot("Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X)") == "no"
    assert service._detect_bot("Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120.0.0.0") == "no"
    
    # Suspicious
    assert service._detect_bot("") == "maybe"
    assert service._detect_bot("curl") == "yes"


@pytest.mark.asyncio
async def test_user_agent_parsing():
    """Test user agent parsing."""
    from app.services.analytics import AnalyticsService
    
    service = AnalyticsService.__new__(AnalyticsService)
    
    # iPhone Safari
    result = service._parse_user_agent(
        "Mozilla/5.0 (iPhone; CPU iPhone OS 15_0 like Mac OS X) "
        "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/15.0 Mobile/15E148 Safari/604.1"
    )
    assert result["type"] == "mobile"
    assert "iOS" in result["os"]
    assert "Safari" in result["browser"]
    
    # Android Chrome
    result = service._parse_user_agent(
        "Mozilla/5.0 (Linux; Android 12; Pixel 6) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Mobile Safari/537.36"
    )
    assert result["type"] == "mobile"
    assert "Android" in result["os"]
    assert "Chrome" in result["browser"]
    
    # Desktop Chrome
    result = service._parse_user_agent(
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    )
    assert result["type"] == "desktop"
