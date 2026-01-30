from typing import List, Optional
from uuid import UUID
from datetime import datetime
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from app.models.owner import Owner, OwnerStatus
from app.repositories.owner import OwnerRepository
from app.repositories.plan import PlanRepository
from app.schemas.owner import OwnerUpdate, OwnerApproval, OwnerResponse


class OwnerService:
    """Service for owner management."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.owner_repo = OwnerRepository(session)
        self.plan_repo = PlanRepository(session)
    
    async def get_owner(self, owner_id: UUID) -> Owner:
        """Get owner by ID."""
        owner = await self.owner_repo.get_by_id(owner_id)
        if not owner:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Owner not found"
            )
        return owner
    
    async def get_owner_with_plan(self, owner_id: UUID) -> Owner:
        """Get owner with plan loaded."""
        owner = await self.owner_repo.get_with_plan(owner_id)
        if not owner:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Owner not found"
            )
        return owner
    
    async def get_all_owners(
        self,
        skip: int = 0,
        limit: int = 100,
        status_filter: Optional[OwnerStatus] = None
    ) -> List[Owner]:
        """Get all owners with optional status filter."""
        if status_filter:
            return await self.owner_repo.get_by_status(status_filter, skip, limit)
        return await self.owner_repo.get_all(skip, limit)
    
    async def get_pending_owners(self) -> List[Owner]:
        """Get all owners pending approval."""
        return await self.owner_repo.get_pending_owners()
    
    async def update_owner(
        self,
        owner_id: UUID,
        update_data: OwnerUpdate
    ) -> Owner:
        """Update owner profile."""
        owner = await self.get_owner(owner_id)
        
        updated = await self.owner_repo.update(
            owner_id,
            update_data.model_dump(exclude_unset=True)
        )
        
        return updated
    
    async def approve_or_reject_owner(
        self,
        owner_id: UUID,
        approval_data: OwnerApproval,
        admin_id: UUID
    ) -> Owner:
        """Approve or reject an owner (admin only)."""
        owner = await self.get_owner(owner_id)
        
        if owner.status != OwnerStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Owner is already {owner.status.value}"
            )
        
        update_data = {
            "status": approval_data.status,
        }
        
        if approval_data.status == OwnerStatus.APPROVED:
            # Assign plan
            if approval_data.plan_id:
                plan = await self.plan_repo.get_by_id(approval_data.plan_id)
                if not plan:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Invalid plan ID"
                    )
                update_data["plan_id"] = approval_data.plan_id
            else:
                # Assign default plan
                default_plan = await self.plan_repo.get_default_plan()
                if default_plan:
                    update_data["plan_id"] = default_plan.id
            
            update_data["approved_at"] = datetime.utcnow()
            update_data["approved_by"] = admin_id
            update_data["rejection_reason"] = None
        
        elif approval_data.status == OwnerStatus.REJECTED:
            update_data["rejection_reason"] = approval_data.rejection_reason
        
        updated = await self.owner_repo.update(owner_id, update_data)
        return updated
    
    async def suspend_owner(self, owner_id: UUID) -> Owner:
        """Suspend an owner account."""
        owner = await self.get_owner(owner_id)
        
        if owner.status == OwnerStatus.SUSPENDED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Owner is already suspended"
            )
        
        updated = await self.owner_repo.update(
            owner_id,
            {"status": OwnerStatus.SUSPENDED}
        )
        return updated
    
    async def reactivate_owner(self, owner_id: UUID) -> Owner:
        """Reactivate a suspended owner."""
        owner = await self.get_owner(owner_id)
        
        if owner.status != OwnerStatus.SUSPENDED:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Owner is not suspended"
            )
        
        updated = await self.owner_repo.update(
            owner_id,
            {"status": OwnerStatus.APPROVED}
        )
        return updated
    
    async def change_owner_plan(
        self,
        owner_id: UUID,
        plan_id: UUID
    ) -> Owner:
        """Change an owner's plan (admin only)."""
        owner = await self.get_owner(owner_id)
        
        plan = await self.plan_repo.get_by_id(plan_id)
        if not plan:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Plan not found"
            )
        
        if not plan.is_active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot assign inactive plan"
            )
        
        updated = await self.owner_repo.update(owner_id, {"plan_id": plan_id})
        return updated
    
    async def get_owner_stats(self) -> dict:
        """Get owner statistics for admin dashboard."""
        total = await self.owner_repo.count()
        pending = await self.owner_repo.count_by_status(OwnerStatus.PENDING)
        approved = await self.owner_repo.count_by_status(OwnerStatus.APPROVED)
        rejected = await self.owner_repo.count_by_status(OwnerStatus.REJECTED)
        suspended = await self.owner_repo.count_by_status(OwnerStatus.SUSPENDED)
        
        return {
            "total": total,
            "pending": pending,
            "approved": approved,
            "rejected": rejected,
            "suspended": suspended,
        }
