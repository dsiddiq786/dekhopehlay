from typing import Tuple
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from app.models.owner import Owner
from app.models.plan import Plan
from app.repositories.owner import OwnerRepository
from app.repositories.plan import PlanRepository


class PlanEnforcementService:
    """Service for enforcing plan limits."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.owner_repo = OwnerRepository(session)
        self.plan_repo = PlanRepository(session)
    
    async def get_owner_with_plan(self, owner_id: UUID) -> Tuple[Owner, Plan]:
        """Get owner with their plan, raise error if no plan."""
        owner = await self.owner_repo.get_with_plan(owner_id)
        
        if not owner:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Owner not found"
            )
        
        if not owner.plan:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No plan assigned. Please contact support."
            )
        
        return owner, owner.plan
    
    async def check_can_create_menu(self, owner_id: UUID) -> bool:
        """Check if owner can create a new menu based on plan limits."""
        owner, plan = await self.get_owner_with_plan(owner_id)
        
        if owner.current_menus >= plan.max_menus:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Menu limit reached. Your plan allows {plan.max_menus} menus. "
                       f"Upgrade your plan to create more menus."
            )
        
        return True
    
    async def check_can_create_item(self, owner_id: UUID) -> bool:
        """Check if owner can create a new item based on plan limits."""
        owner, plan = await self.get_owner_with_plan(owner_id)
        
        if owner.current_items >= plan.max_items_total:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Item limit reached. Your plan allows {plan.max_items_total} items. "
                       f"Upgrade your plan to add more items."
            )
        
        return True
    
    async def check_upload_size(
        self,
        owner_id: UUID,
        size_bytes: int,
        is_model: bool = False
    ) -> bool:
        """Check if upload size is within plan limits."""
        owner, plan = await self.get_owner_with_plan(owner_id)
        
        size_mb = size_bytes / (1024 * 1024)
        
        # Check individual model size limit
        if is_model and size_mb > plan.max_model_size_mb:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Model size ({size_mb:.1f}MB) exceeds your plan limit "
                       f"({plan.max_model_size_mb}MB). Compress the model or upgrade your plan."
            )
        
        # Check total storage limit
        new_total_mb = owner.current_storage_mb + size_mb
        if new_total_mb > plan.max_storage_mb:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Storage limit reached. Your plan allows {plan.max_storage_mb}MB. "
                       f"Current usage: {owner.current_storage_mb}MB. "
                       f"Delete some files or upgrade your plan."
            )
        
        return True
    
    async def increment_menu_count(self, owner_id: UUID) -> None:
        """Increment owner's menu count."""
        await self.owner_repo.update_usage(owner_id, menus_delta=1)
    
    async def decrement_menu_count(self, owner_id: UUID) -> None:
        """Decrement owner's menu count."""
        await self.owner_repo.update_usage(owner_id, menus_delta=-1)
    
    async def increment_item_count(self, owner_id: UUID) -> None:
        """Increment owner's item count."""
        await self.owner_repo.update_usage(owner_id, items_delta=1)
    
    async def decrement_item_count(self, owner_id: UUID) -> None:
        """Decrement owner's item count."""
        await self.owner_repo.update_usage(owner_id, items_delta=-1)
    
    async def update_storage_usage(self, owner_id: UUID, delta_bytes: int) -> None:
        """Update owner's storage usage."""
        delta_mb = int(delta_bytes / (1024 * 1024))
        if delta_mb != 0:
            await self.owner_repo.update_usage(owner_id, storage_delta_mb=delta_mb)
    
    async def get_usage_summary(self, owner_id: UUID) -> dict:
        """Get owner's current usage vs plan limits."""
        owner, plan = await self.get_owner_with_plan(owner_id)
        
        return {
            "menus": {
                "current": owner.current_menus,
                "limit": plan.max_menus,
                "percentage": (owner.current_menus / plan.max_menus) * 100 if plan.max_menus > 0 else 0
            },
            "items": {
                "current": owner.current_items,
                "limit": plan.max_items_total,
                "percentage": (owner.current_items / plan.max_items_total) * 100 if plan.max_items_total > 0 else 0
            },
            "storage_mb": {
                "current": owner.current_storage_mb,
                "limit": plan.max_storage_mb,
                "percentage": (owner.current_storage_mb / plan.max_storage_mb) * 100 if plan.max_storage_mb > 0 else 0
            },
            "model_size_limit_mb": plan.max_model_size_mb,
            "analytics_retention_days": plan.analytics_retention_days,
            "model_quality_tier": plan.model_quality_tier,
            "plan_name": plan.name,
        }
