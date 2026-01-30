from typing import Optional, List
from uuid import UUID
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.owner import Owner, OwnerStatus
from app.repositories.base import BaseRepository


class OwnerRepository(BaseRepository[Owner]):
    """Repository for Owner model with tenant isolation."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(Owner, session)
    
    async def get_by_email(self, email: str) -> Optional[Owner]:
        """Get an owner by email."""
        result = await self.session.execute(
            select(Owner).where(Owner.email == email)
        )
        return result.scalar_one_or_none()
    
    async def get_with_plan(self, owner_id: UUID) -> Optional[Owner]:
        """Get an owner with plan details loaded."""
        result = await self.session.execute(
            select(Owner)
            .where(Owner.id == owner_id)
            .options(selectinload(Owner.plan))
        )
        return result.scalar_one_or_none()
    
    async def get_by_status(
        self,
        status: OwnerStatus,
        skip: int = 0,
        limit: int = 100
    ) -> List[Owner]:
        """Get owners by status."""
        result = await self.session.execute(
            select(Owner)
            .where(Owner.status == status)
            .offset(skip)
            .limit(limit)
            .order_by(Owner.created_at.desc())
        )
        return list(result.scalars().all())
    
    async def get_pending_owners(self) -> List[Owner]:
        """Get all pending owners awaiting approval."""
        return await self.get_by_status(OwnerStatus.PENDING)
    
    async def get_approved_owners(
        self,
        skip: int = 0,
        limit: int = 100
    ) -> List[Owner]:
        """Get all approved owners."""
        return await self.get_by_status(OwnerStatus.APPROVED, skip, limit)
    
    async def count_by_status(self, status: OwnerStatus) -> int:
        """Count owners by status."""
        result = await self.session.execute(
            select(func.count())
            .select_from(Owner)
            .where(Owner.status == status)
        )
        return result.scalar() or 0
    
    async def update_usage(
        self,
        owner_id: UUID,
        menus_delta: int = 0,
        items_delta: int = 0,
        storage_delta_mb: int = 0
    ) -> None:
        """Update owner usage counters atomically."""
        from sqlalchemy import update
        
        updates = {}
        if menus_delta != 0:
            updates["current_menus"] = Owner.current_menus + menus_delta
        if items_delta != 0:
            updates["current_items"] = Owner.current_items + items_delta
        if storage_delta_mb != 0:
            updates["current_storage_mb"] = Owner.current_storage_mb + storage_delta_mb
        
        if updates:
            await self.session.execute(
                update(Owner)
                .where(Owner.id == owner_id)
                .values(**updates)
            )
            await self.session.flush()
    
    async def get_total_storage_used(self) -> int:
        """Get total storage used by all owners in MB."""
        result = await self.session.execute(
            select(func.sum(Owner.current_storage_mb))
        )
        return result.scalar() or 0
