from typing import Optional, List
from uuid import UUID
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.menu import Menu
from app.repositories.base import BaseRepository


class MenuRepository(BaseRepository[Menu]):
    """Repository for Menu model with tenant isolation."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(Menu, session)
    
    async def get_by_owner(
        self,
        owner_id: UUID,
        skip: int = 0,
        limit: int = 100,
        include_inactive: bool = False
    ) -> List[Menu]:
        """Get menus by owner ID (tenant-isolated)."""
        query = select(Menu).where(Menu.owner_id == owner_id)
        
        if not include_inactive:
            query = query.where(Menu.is_active == True)
        
        query = query.offset(skip).limit(limit).order_by(Menu.created_at.desc())
        
        result = await self.session.execute(query)
        return list(result.scalars().all())
    
    async def get_by_slug(self, slug: str) -> Optional[Menu]:
        """Get a menu by its public slug."""
        result = await self.session.execute(
            select(Menu)
            .where(Menu.slug == slug)
            .where(Menu.is_active == True)
        )
        return result.scalar_one_or_none()
    
    async def get_by_slug_with_items(self, slug: str) -> Optional[Menu]:
        """Get a menu by slug with items loaded."""
        result = await self.session.execute(
            select(Menu)
            .where(Menu.slug == slug)
            .where(Menu.is_active == True)
            .options(selectinload(Menu.items))
        )
        return result.scalar_one_or_none()
    
    async def get_by_owner_and_id(
        self,
        owner_id: UUID,
        menu_id: UUID
    ) -> Optional[Menu]:
        """Get a specific menu ensuring owner isolation."""
        result = await self.session.execute(
            select(Menu)
            .where(Menu.id == menu_id)
            .where(Menu.owner_id == owner_id)
        )
        return result.scalar_one_or_none()
    
    async def get_with_items(
        self,
        owner_id: UUID,
        menu_id: UUID
    ) -> Optional[Menu]:
        """Get a menu with items loaded (owner-isolated)."""
        result = await self.session.execute(
            select(Menu)
            .where(Menu.id == menu_id)
            .where(Menu.owner_id == owner_id)
            .options(selectinload(Menu.items))
        )
        return result.scalar_one_or_none()
    
    async def slug_exists(self, slug: str, exclude_id: Optional[UUID] = None) -> bool:
        """Check if a slug already exists."""
        query = select(func.count()).select_from(Menu).where(Menu.slug == slug)
        if exclude_id:
            query = query.where(Menu.id != exclude_id)
        result = await self.session.execute(query)
        return (result.scalar() or 0) > 0
    
    async def count_by_owner(self, owner_id: UUID) -> int:
        """Count menus for an owner."""
        result = await self.session.execute(
            select(func.count())
            .select_from(Menu)
            .where(Menu.owner_id == owner_id)
        )
        return result.scalar() or 0
