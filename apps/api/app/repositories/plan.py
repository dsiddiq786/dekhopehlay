from typing import Optional, List
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.plan import Plan
from app.repositories.base import BaseRepository


class PlanRepository(BaseRepository[Plan]):
    """Repository for Plan model."""
    
    def __init__(self, session: AsyncSession):
        super().__init__(Plan, session)
    
    async def get_by_name(self, name: str) -> Optional[Plan]:
        """Get a plan by name."""
        result = await self.session.execute(
            select(Plan).where(Plan.name == name)
        )
        return result.scalar_one_or_none()
    
    async def get_default_plan(self) -> Optional[Plan]:
        """Get the default plan."""
        result = await self.session.execute(
            select(Plan)
            .where(Plan.is_default == True)
            .where(Plan.is_active == True)
        )
        return result.scalar_one_or_none()
    
    async def get_active_plans(self) -> List[Plan]:
        """Get all active plans ordered by sort_order."""
        result = await self.session.execute(
            select(Plan)
            .where(Plan.is_active == True)
            .order_by(Plan.sort_order)
        )
        return list(result.scalars().all())
    
    async def set_as_default(self, plan_id) -> None:
        """Set a plan as default (unset all others)."""
        # Unset all defaults
        from sqlalchemy import update
        await self.session.execute(
            update(Plan).values(is_default=False)
        )
        # Set the new default
        await self.session.execute(
            update(Plan)
            .where(Plan.id == plan_id)
            .values(is_default=True)
        )
        await self.session.flush()
