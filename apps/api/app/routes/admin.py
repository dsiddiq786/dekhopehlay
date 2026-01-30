from typing import List, Optional
from uuid import UUID
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import require_super_admin
from app.models.owner import OwnerStatus
from app.services.owner import OwnerService
from app.services.auth import AuthService
from app.repositories.plan import PlanRepository
from app.repositories.menu import MenuRepository
from app.repositories.item import ItemRepository
from app.repositories.analytics import AnalyticsRepository
from app.schemas.owner import OwnerResponse, OwnerApproval
from app.schemas.plan import PlanCreate, PlanUpdate, PlanResponse
from app.schemas.user import UserCreate, UserResponse
from datetime import datetime, timedelta

router = APIRouter()


# === Admin User Management ===

@router.post("/users", response_model=UserResponse)
async def create_admin_user(
    user_data: UserCreate,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_super_admin)
):
    """Create a new super admin user."""
    auth_service = AuthService(db)
    user = await auth_service.create_admin(user_data)
    return UserResponse.model_validate(user)


# === Plan Management ===

@router.get("/plans", response_model=List[PlanResponse])
async def list_plans(
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_super_admin)
):
    """List all plans."""
    plan_repo = PlanRepository(db)
    plans = await plan_repo.get_all()
    return [PlanResponse.model_validate(p) for p in plans]


@router.post("/plans", response_model=PlanResponse)
async def create_plan(
    plan_data: PlanCreate,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_super_admin)
):
    """Create a new plan."""
    plan_repo = PlanRepository(db)
    
    # Check if name exists
    existing = await plan_repo.get_by_name(plan_data.name)
    if existing:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Plan with this name already exists"
        )
    
    plan = await plan_repo.create(plan_data.model_dump())
    
    # If this is the first plan or marked as default, set it
    if plan_data.is_default:
        await plan_repo.set_as_default(plan.id)
    
    return PlanResponse.model_validate(plan)


@router.put("/plans/{plan_id}", response_model=PlanResponse)
async def update_plan(
    plan_id: UUID,
    plan_data: PlanUpdate,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_super_admin)
):
    """Update a plan."""
    plan_repo = PlanRepository(db)
    
    plan = await plan_repo.get_by_id(plan_id)
    if not plan:
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Plan not found"
        )
    
    updated = await plan_repo.update(plan_id, plan_data.model_dump(exclude_unset=True))
    
    if plan_data.is_default:
        await plan_repo.set_as_default(plan_id)
    
    return PlanResponse.model_validate(updated)


@router.delete("/plans/{plan_id}")
async def delete_plan(
    plan_id: UUID,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_super_admin)
):
    """Deactivate a plan (soft delete)."""
    plan_repo = PlanRepository(db)
    await plan_repo.update(plan_id, {"is_active": False})
    return {"message": "Plan deactivated"}


# === Owner Management ===

@router.get("/owners", response_model=List[OwnerResponse])
async def list_owners(
    status: Optional[OwnerStatus] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_super_admin)
):
    """List all owners with optional status filter."""
    owner_service = OwnerService(db)
    owners = await owner_service.get_all_owners(skip, limit, status)
    return [OwnerResponse.model_validate(o) for o in owners]


@router.get("/owners/pending", response_model=List[OwnerResponse])
async def list_pending_owners(
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_super_admin)
):
    """List owners pending approval."""
    owner_service = OwnerService(db)
    owners = await owner_service.get_pending_owners()
    return [OwnerResponse.model_validate(o) for o in owners]


@router.get("/owners/{owner_id}", response_model=OwnerResponse)
async def get_owner(
    owner_id: UUID,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_super_admin)
):
    """Get owner details."""
    owner_service = OwnerService(db)
    owner = await owner_service.get_owner_with_plan(owner_id)
    return OwnerResponse.model_validate(owner)


@router.post("/owners/{owner_id}/approve", response_model=OwnerResponse)
async def approve_or_reject_owner(
    owner_id: UUID,
    approval_data: OwnerApproval,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_super_admin)
):
    """Approve or reject an owner."""
    owner_service = OwnerService(db)
    admin_id = UUID(token_data["sub"])
    owner = await owner_service.approve_or_reject_owner(owner_id, approval_data, admin_id)
    return OwnerResponse.model_validate(owner)


@router.post("/owners/{owner_id}/suspend", response_model=OwnerResponse)
async def suspend_owner(
    owner_id: UUID,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_super_admin)
):
    """Suspend an owner account."""
    owner_service = OwnerService(db)
    owner = await owner_service.suspend_owner(owner_id)
    return OwnerResponse.model_validate(owner)


@router.post("/owners/{owner_id}/reactivate", response_model=OwnerResponse)
async def reactivate_owner(
    owner_id: UUID,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_super_admin)
):
    """Reactivate a suspended owner."""
    owner_service = OwnerService(db)
    owner = await owner_service.reactivate_owner(owner_id)
    return OwnerResponse.model_validate(owner)


@router.put("/owners/{owner_id}/plan", response_model=OwnerResponse)
async def change_owner_plan(
    owner_id: UUID,
    plan_id: UUID,
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_super_admin)
):
    """Change an owner's plan."""
    owner_service = OwnerService(db)
    owner = await owner_service.change_owner_plan(owner_id, plan_id)
    return OwnerResponse.model_validate(owner)


# === Admin Dashboard ===

@router.get("/dashboard/stats")
async def get_dashboard_stats(
    db: AsyncSession = Depends(get_db),
    token_data: dict = Depends(require_super_admin)
):
    """Get admin dashboard statistics."""
    owner_service = OwnerService(db)
    plan_repo = PlanRepository(db)
    menu_repo = MenuRepository(db)
    item_repo = ItemRepository(db)
    analytics_repo = AnalyticsRepository(db)
    
    # Owner stats
    owner_stats = await owner_service.get_owner_stats()
    
    # Plan stats
    plans = await plan_repo.get_active_plans()
    
    # Content stats
    total_menus = await menu_repo.count()
    total_items = await item_repo.count()
    
    # Analytics stats (last 30 days)
    end_date = datetime.utcnow()
    start_date = end_date - timedelta(days=30)
    global_stats = await analytics_repo.get_global_stats(start_date, end_date)
    
    return {
        "owners": owner_stats,
        "plans": {
            "total": len(plans),
            "list": [{"id": str(p.id), "name": p.name} for p in plans]
        },
        "content": {
            "total_menus": total_menus,
            "total_items": total_items,
        },
        "analytics": global_stats,
    }
