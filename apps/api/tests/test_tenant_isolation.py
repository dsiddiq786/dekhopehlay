import pytest
from uuid import uuid4
from fastapi import HTTPException

from app.services.menu import MenuService
from app.services.item import ItemService
from app.models.owner import Owner, OwnerStatus
from app.models.menu import Menu
from app.models.item import Item
from app.core.security import get_password_hash


@pytest.fixture
async def second_owner(db_session, test_plan):
    """Create a second owner for isolation testing."""
    owner = Owner(
        id=uuid4(),
        email="secondowner@test.com",
        password_hash=get_password_hash("testpass123"),
        business_name="Second Restaurant",
        category="Restaurant",
        phone="+92 300 9999999",
        plan_id=test_plan.id,
        status=OwnerStatus.APPROVED,
        current_menus=0,
        current_items=0,
        current_storage_mb=0,
    )
    db_session.add(owner)
    await db_session.commit()
    await db_session.refresh(owner)
    return owner


@pytest.fixture
async def owner1_menu(db_session, test_owner):
    """Create a menu for the first owner."""
    menu = Menu(
        id=uuid4(),
        owner_id=test_owner.id,
        name="Owner 1 Menu",
        slug="owner1-menu",
        is_active=True,
    )
    db_session.add(menu)
    
    # Update owner menu count
    test_owner.current_menus += 1
    
    await db_session.commit()
    await db_session.refresh(menu)
    return menu


@pytest.fixture
async def owner2_menu(db_session, second_owner):
    """Create a menu for the second owner."""
    menu = Menu(
        id=uuid4(),
        owner_id=second_owner.id,
        name="Owner 2 Menu",
        slug="owner2-menu",
        is_active=True,
    )
    db_session.add(menu)
    
    # Update owner menu count
    second_owner.current_menus += 1
    
    await db_session.commit()
    await db_session.refresh(menu)
    return menu


@pytest.mark.asyncio
async def test_owner_cannot_access_other_owner_menu(
    db_session, test_owner, second_owner, owner2_menu
):
    """Test that owner cannot access another owner's menu."""
    menu_service = MenuService(db_session)
    
    # Owner 1 trying to access Owner 2's menu
    with pytest.raises(HTTPException) as exc_info:
        await menu_service.get_menu(test_owner.id, owner2_menu.id)
    
    assert exc_info.value.status_code == 404
    assert "Menu not found" in exc_info.value.detail


@pytest.mark.asyncio
async def test_owner_can_access_own_menu(
    db_session, test_owner, owner1_menu
):
    """Test that owner can access their own menu."""
    menu_service = MenuService(db_session)
    
    menu = await menu_service.get_menu(test_owner.id, owner1_menu.id)
    
    assert menu is not None
    assert menu.id == owner1_menu.id
    assert menu.owner_id == test_owner.id


@pytest.mark.asyncio
async def test_owner_cannot_update_other_owner_menu(
    db_session, test_owner, owner2_menu
):
    """Test that owner cannot update another owner's menu."""
    menu_service = MenuService(db_session)
    
    from app.schemas.menu import MenuUpdate
    update_data = MenuUpdate(name="Hacked Menu")
    
    with pytest.raises(HTTPException) as exc_info:
        await menu_service.update_menu(test_owner.id, owner2_menu.id, update_data)
    
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_owner_cannot_delete_other_owner_menu(
    db_session, test_owner, owner2_menu
):
    """Test that owner cannot delete another owner's menu."""
    menu_service = MenuService(db_session)
    
    with pytest.raises(HTTPException) as exc_info:
        await menu_service.delete_menu(test_owner.id, owner2_menu.id)
    
    assert exc_info.value.status_code == 404


@pytest.mark.asyncio
async def test_list_menus_only_shows_own_menus(
    db_session, test_owner, second_owner, owner1_menu, owner2_menu
):
    """Test that listing menus only shows owner's own menus."""
    menu_service = MenuService(db_session)
    
    # Owner 1's menus
    owner1_menus = await menu_service.get_menus_by_owner(test_owner.id)
    
    assert len(owner1_menus) == 1
    assert owner1_menus[0].id == owner1_menu.id
    
    # Owner 2's menus
    owner2_menus = await menu_service.get_menus_by_owner(second_owner.id)
    
    assert len(owner2_menus) == 1
    assert owner2_menus[0].id == owner2_menu.id


@pytest.mark.asyncio
async def test_owner_cannot_create_item_in_other_owner_menu(
    db_session, test_owner, owner2_menu
):
    """Test that owner cannot create item in another owner's menu."""
    item_service = ItemService(db_session)
    
    from app.schemas.item import ItemCreate
    from decimal import Decimal
    
    item_data = ItemCreate(
        menu_id=owner2_menu.id,
        name="Hacked Item",
        price_pkr=Decimal("999.00"),
        poster_url="http://example.com/poster.jpg",
        model_url="http://example.com/model.glb",
    )
    
    with pytest.raises(HTTPException) as exc_info:
        await item_service.create_item(test_owner.id, item_data)
    
    assert exc_info.value.status_code == 404
    assert "Menu not found" in exc_info.value.detail


@pytest.mark.asyncio
async def test_owner_cannot_access_item_via_wrong_owner(
    db_session, test_owner, second_owner, owner2_menu
):
    """Test that owner cannot access items from other owner's menu."""
    item_service = ItemService(db_session)
    
    # Create an item in owner 2's menu
    item = Item(
        id=uuid4(),
        menu_id=owner2_menu.id,
        name="Owner 2 Item",
        price_pkr=500.00,
        poster_url="http://example.com/poster.jpg",
        model_url="http://example.com/model.glb",
        is_active=True,
    )
    db_session.add(item)
    await db_session.commit()
    
    # Owner 1 trying to access Owner 2's item
    with pytest.raises(HTTPException) as exc_info:
        await item_service.get_item(test_owner.id, item.id)
    
    assert exc_info.value.status_code == 404
