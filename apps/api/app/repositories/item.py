from typing import Optional, List
from uuid import UUID
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.item import Item
from app.models.menu import Menu
from app.repositories.base import BaseRepository


class ItemRepository(BaseRepository[Item]):
    """Repository for Item model with tenant isolation."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(Item, session)
    
    async def get_by_menu(
        self,
        menu_id: UUID,
        skip: int = 0,
        limit: int = 100,
        include_inactive: bool = False
    ) -> List[Item]:
        """Get items by menu ID."""
        query = select(Item).where(Item.menu_id == menu_id)
        
        if not include_inactive:
            query = query.where(Item.is_active == True)
        
        query = query.offset(skip).limit(limit).order_by(Item.sort_order, Item.created_at.desc())
        
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def get_by_owner_and_id(
        self,
        owner_id: UUID,
        item_id: UUID
    ) -> Optional[Item]:
        """Get an item ensuring owner isolation via menu."""
        result = await self.session.execute(
            select(Item)
            .join(Menu)
            .where(Item.id == item_id)
            .where(Menu.owner_id == owner_id)
        )
        return result.scalar_one_or_none()
    
    async def get_by_menu_and_id(
        self,
        menu_id: UUID,
        item_id: UUID
    ) -> Optional[Item]:
        """Get an item by menu and item ID."""
        result = await self.session.execute(
            select(Item)
            .where(Item.id == item_id)
            .where(Item.menu_id == menu_id)
        )
        return result.scalar_one_or_none()
    
    async def get_featured_items(self, menu_id: UUID) -> List[Item]:
        """Get featured items for a menu."""
        result = await self.session.execute(
            select(Item)
            .where(Item.menu_id == menu_id)
            .where(Item.is_active == True)
            .where(Item.is_featured == True)
            .order_by(Item.sort_order)
        )
        return list(result.scalars().all())
    
    async def count_by_menu(self, menu_id: UUID) -> int:
        """Count items in a menu."""
        result = await self.session.execute(
            select(func.count())
            .select_from(Item)
            .where(Item.menu_id == menu_id)
        )
        return result.scalar() or 0
    
    async def count_by_owner(self, owner_id: UUID) -> int:
        """Count all items for an owner across all menus."""
        result = await self.session.execute(
            select(func.count())
            .select_from(Item)
            .join(Menu)
            .where(Menu.owner_id == owner_id)
        )
        return result.scalar() or 0
    
    async def get_total_model_size_by_owner(self, owner_id: UUID) -> int:
        """Get total model size in bytes for an owner."""
        result = await self.session.execute(
            select(func.sum(Item.model_size_bytes))
            .join(Menu)
            .where(Menu.owner_id == owner_id)
        )
        return result.scalar() or 0
    
    async def update_model_status(
        self,
        item_id: UUID,
        status: str,
        model_url_lod_med: Optional[str] = None,
        model_url_lod_low: Optional[str] = None
    ) -> None:
        """Update model processing status and LOD URLs."""
        from sqlalchemy import update
        
        updates = {"model_processing_status": status}
        if model_url_lod_med:
            updates["model_url_lod_med"] = model_url_lod_med
        if model_url_lod_low:
            updates["model_url_lod_low"] = model_url_lod_low
        
        await self.session.execute(
            update(Item)
            .where(Item.id == item_id)
            .values(**updates)
        )
        await self.session.flush()
    
    async def get_by_id(self, item_id: UUID) -> Optional[Item]:
        """Get an item by ID without owner isolation."""
        result = await self.session.execute(
            select(Item).where(Item.id == item_id)
        )
        return result.scalar_one_or_none()
    
    async def get_by_processing_status(
        self,
        status: str,
        limit: int = 100
    ) -> List[Item]:
        """Get items by processing status (for background worker)."""
        result = await self.session.execute(
            select(Item)
            .where(Item.model_processing_status == status)
            .limit(limit)
        )
        return list(result.scalars().all())
