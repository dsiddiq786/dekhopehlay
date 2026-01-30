from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.services.menu import MenuService
from app.services.item import ItemService
from app.repositories.owner import OwnerRepository
from app.schemas.menu import MenuPublicResponse
from app.schemas.item import ItemPublicResponse

router = APIRouter()


@router.get("/menus/{slug}", response_model=MenuPublicResponse)
async def get_public_menu(
    slug: str,
    db: AsyncSession = Depends(get_db)
):
    """
    Get a public menu by slug.
    This is the endpoint accessed when scanning a QR code.
    """
    menu_service = MenuService(db)
    owner_repo = OwnerRepository(db)
    
    menu = await menu_service.get_public_menu(slug)
    owner = await owner_repo.get_by_id(menu.owner_id)
    
    # Filter to only active items
    active_items = [item for item in menu.items if item.is_active]
    
    return MenuPublicResponse(
        id=menu.id,
        name=menu.name,
        description=menu.description,
        slug=menu.slug,
        owner_name=owner.business_name if owner else "Unknown",
        owner_logo=owner.logo_url if owner else None,
        items=[ItemPublicResponse.model_validate(item) for item in active_items]
    )


@router.get("/menus/{slug}/items/{item_id}", response_model=ItemPublicResponse)
async def get_public_item(
    slug: str,
    item_id: UUID,
    db: AsyncSession = Depends(get_db)
):
    """Get a single item from a public menu."""
    menu_service = MenuService(db)
    item_service = ItemService(db)
    
    # Verify menu exists
    menu = await menu_service.get_public_menu(slug)
    
    # Get item
    item = await item_service.get_public_item(menu.id, item_id)
    
    return ItemPublicResponse.model_validate(item)
