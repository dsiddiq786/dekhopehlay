from typing import Optional, List
from uuid import UUID
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.asset import Asset, AssetType
from app.repositories.base import BaseRepository


class AssetRepository(BaseRepository[Asset]):
    """Repository for Asset model."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(Asset, session)
    
    async def get_by_s3_key(self, s3_key: str) -> Optional[Asset]:
        """Get an asset by S3 key."""
        result = await self.session.execute(
            select(Asset).where(Asset.s3_key == s3_key)
        )
        return result.scalar_one_or_none()
    
    async def get_by_item(self, item_id: UUID) -> List[Asset]:
        """Get all assets for an item."""
        result = await self.session.execute(
            select(Asset)
            .where(Asset.item_id == item_id)
            .order_by(Asset.created_at.desc())
        )
        return list(result.scalars().all())
    
    async def get_by_owner(self, owner_id: UUID) -> List[Asset]:
        """Get all assets for an owner."""
        result = await self.session.execute(
            select(Asset)
            .where(Asset.owner_id == owner_id)
            .order_by(Asset.created_at.desc())
        )
        return list(result.scalars().all())
    
    async def get_by_menu(self, menu_id: UUID) -> List[Asset]:
        """Get all assets for a menu."""
        result = await self.session.execute(
            select(Asset)
            .where(Asset.menu_id == menu_id)
            .order_by(Asset.created_at.desc())
        )
        return list(result.scalars().all())
    
    async def get_total_size_by_owner(self, owner_id: UUID) -> int:
        """Get total asset size in bytes for an owner."""
        result = await self.session.execute(
            select(func.sum(Asset.size_bytes))
            .where(Asset.owner_id == owner_id)
        )
        return result.scalar() or 0
    
    async def delete_by_item(self, item_id: UUID) -> int:
        """Delete all assets for an item."""
        from sqlalchemy import delete
        result = await self.session.execute(
            delete(Asset).where(Asset.item_id == item_id)
        )
        await self.session.flush()
        return result.rowcount
