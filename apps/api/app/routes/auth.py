from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.services.auth import AuthService
from app.schemas.user import UserLogin, TokenResponse
from app.schemas.owner import OwnerSignup, OwnerLogin, OwnerTokenResponse, OwnerResponse

router = APIRouter()


# === Admin Auth ===

@router.post("/admin/login", response_model=TokenResponse)
async def admin_login(
    login_data: UserLogin,
    db: AsyncSession = Depends(get_db)
):
    """Authenticate super admin and get access token."""
    auth_service = AuthService(db)
    return await auth_service.authenticate_admin(login_data)


# === Owner Auth ===

@router.post("/owner/signup", response_model=OwnerResponse)
async def owner_signup(
    signup_data: OwnerSignup,
    db: AsyncSession = Depends(get_db)
):
    """
    Register a new business owner.
    Account will be in PENDING status until approved by admin.
    """
    auth_service = AuthService(db)
    owner = await auth_service.signup_owner(signup_data)
    return OwnerResponse.model_validate(owner)


@router.post("/owner/login", response_model=OwnerTokenResponse)
async def owner_login(
    login_data: OwnerLogin,
    db: AsyncSession = Depends(get_db)
):
    """
    Authenticate owner and get access token.
    Only approved owners can login.
    """
    auth_service = AuthService(db)
    return await auth_service.authenticate_owner(login_data)
