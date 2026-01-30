import pytest
from uuid import UUID
from fastapi import HTTPException

from app.services.plan_enforcement import PlanEnforcementService
from app.models.owner import Owner
from app.models.plan import Plan


@pytest.mark.asyncio
async def test_check_can_create_menu_within_limit(db_session, test_owner):
    """Test that owner can create menu when within limit."""
    service = PlanEnforcementService(db_session)
    
    # Owner has 0 menus, plan allows 5
    result = await service.check_can_create_menu(test_owner.id)
    assert result is True


@pytest.mark.asyncio
async def test_check_cannot_create_menu_at_limit(db_session, test_owner, test_plan):
    """Test that owner cannot create menu when at limit."""
    service = PlanEnforcementService(db_session)
    
    # Set owner at limit
    test_owner.current_menus = test_plan.max_menus
    await db_session.commit()
    
    with pytest.raises(HTTPException) as exc_info:
        await service.check_can_create_menu(test_owner.id)
    
    assert exc_info.value.status_code == 403
    assert "Menu limit reached" in exc_info.value.detail


@pytest.mark.asyncio
async def test_check_can_create_item_within_limit(db_session, test_owner):
    """Test that owner can create item when within limit."""
    service = PlanEnforcementService(db_session)
    
    result = await service.check_can_create_item(test_owner.id)
    assert result is True


@pytest.mark.asyncio
async def test_check_cannot_create_item_at_limit(db_session, test_owner, test_plan):
    """Test that owner cannot create item when at limit."""
    service = PlanEnforcementService(db_session)
    
    # Set owner at limit
    test_owner.current_items = test_plan.max_items_total
    await db_session.commit()
    
    with pytest.raises(HTTPException) as exc_info:
        await service.check_can_create_item(test_owner.id)
    
    assert exc_info.value.status_code == 403
    assert "Item limit reached" in exc_info.value.detail


@pytest.mark.asyncio
async def test_check_upload_size_within_limit(db_session, test_owner, test_plan):
    """Test that upload is allowed within size limits."""
    service = PlanEnforcementService(db_session)
    
    # 5MB file, plan allows 20MB per model and 1000MB total
    result = await service.check_upload_size(
        test_owner.id,
        size_bytes=5 * 1024 * 1024,
        is_model=True
    )
    assert result is True


@pytest.mark.asyncio
async def test_check_upload_size_exceeds_model_limit(db_session, test_owner, test_plan):
    """Test that upload fails when model exceeds size limit."""
    service = PlanEnforcementService(db_session)
    
    # 25MB file, plan allows 20MB per model
    with pytest.raises(HTTPException) as exc_info:
        await service.check_upload_size(
            test_owner.id,
            size_bytes=25 * 1024 * 1024,
            is_model=True
        )
    
    assert exc_info.value.status_code == 403
    assert "Model size" in exc_info.value.detail


@pytest.mark.asyncio
async def test_check_upload_size_exceeds_storage_limit(db_session, test_owner, test_plan):
    """Test that upload fails when storage limit would be exceeded."""
    service = PlanEnforcementService(db_session)
    
    # Set owner near storage limit
    test_owner.current_storage_mb = test_plan.max_storage_mb - 5
    await db_session.commit()
    
    # Try to upload 10MB
    with pytest.raises(HTTPException) as exc_info:
        await service.check_upload_size(
            test_owner.id,
            size_bytes=10 * 1024 * 1024,
            is_model=False
        )
    
    assert exc_info.value.status_code == 403
    assert "Storage limit reached" in exc_info.value.detail


@pytest.mark.asyncio
async def test_increment_menu_count(db_session, test_owner):
    """Test incrementing menu count."""
    service = PlanEnforcementService(db_session)
    
    initial_count = test_owner.current_menus
    await service.increment_menu_count(test_owner.id)
    
    await db_session.refresh(test_owner)
    assert test_owner.current_menus == initial_count + 1


@pytest.mark.asyncio
async def test_decrement_menu_count(db_session, test_owner):
    """Test decrementing menu count."""
    service = PlanEnforcementService(db_session)
    
    # Set initial count
    test_owner.current_menus = 3
    await db_session.commit()
    
    await service.decrement_menu_count(test_owner.id)
    
    await db_session.refresh(test_owner)
    assert test_owner.current_menus == 2


@pytest.mark.asyncio
async def test_get_usage_summary(db_session, test_owner, test_plan):
    """Test getting usage summary."""
    service = PlanEnforcementService(db_session)
    
    # Set some usage
    test_owner.current_menus = 2
    test_owner.current_items = 10
    test_owner.current_storage_mb = 200
    await db_session.commit()
    
    summary = await service.get_usage_summary(test_owner.id)
    
    assert summary["menus"]["current"] == 2
    assert summary["menus"]["limit"] == test_plan.max_menus
    assert summary["items"]["current"] == 10
    assert summary["items"]["limit"] == test_plan.max_items_total
    assert summary["storage_mb"]["current"] == 200
    assert summary["storage_mb"]["limit"] == test_plan.max_storage_mb
    assert summary["plan_name"] == test_plan.name
