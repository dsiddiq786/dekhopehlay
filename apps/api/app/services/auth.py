from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token
)
from app.core.config import settings
from app.models.user import User
from app.models.owner import Owner, OwnerStatus
from app.repositories.user import UserRepository
from app.repositories.owner import OwnerRepository
from app.schemas.user import UserCreate, UserLogin, TokenResponse, UserResponse
from app.schemas.owner import OwnerSignup, OwnerLogin, OwnerTokenResponse, OwnerResponse


class AuthService:
    """Authentication service for users and owners."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.user_repo = UserRepository(session)
        self.owner_repo = OwnerRepository(session)
    
    # === Super Admin Authentication ===
    
    async def create_admin(self, user_data: UserCreate) -> User:
        """Create a new super admin user."""
        # Check if email exists
        existing = await self.user_repo.get_by_email(user_data.email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        
        # Create user
        user = await self.user_repo.create({
            "email": user_data.email,
            "password_hash": get_password_hash(user_data.password),
            "full_name": user_data.full_name,
            "is_super_admin": True,
            "is_active": True,
        })
        
        return user
    
    async def authenticate_admin(self, login_data: UserLogin) -> TokenResponse:
        """Authenticate a super admin and return token."""
        user = await self.user_repo.get_by_email(login_data.email)
        
        if not user or not verify_password(login_data.password, user.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password"
            )
        
        if not user.is_active:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is disabled"
            )
        
        # Create token
        token_data = {
            "sub": str(user.id),
            "email": user.email,
            "role": "super_admin",
        }
        access_token = create_access_token(token_data)
        
        return TokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=settings.JWT_EXPIRE_MINUTES * 60,
            user=UserResponse.model_validate(user)
        )
    
    # === Owner Authentication ===
    
    async def signup_owner(self, signup_data: OwnerSignup) -> Owner:
        """Register a new owner (pending approval)."""
        # Check if email exists
        existing = await self.owner_repo.get_by_email(signup_data.email)
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Email already registered"
            )
        
        # Create owner with pending status
        owner = await self.owner_repo.create({
            "email": signup_data.email,
            "password_hash": get_password_hash(signup_data.password),
            "business_name": signup_data.business_name,
            "category": signup_data.category,
            "phone": signup_data.phone,
            "whatsapp": signup_data.whatsapp,
            "address": signup_data.address,
            "payment_account": signup_data.payment_account,
            "status": OwnerStatus.PENDING,
        })
        
        return owner
    
    async def authenticate_owner(self, login_data: OwnerLogin) -> OwnerTokenResponse:
        """Authenticate an owner and return token."""
        owner = await self.owner_repo.get_by_email(login_data.email)
        
        if not owner or not verify_password(login_data.password, owner.password_hash):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password"
            )
        
        # Check status
        if owner.status == OwnerStatus.PENDING:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your account is pending approval"
            )
        
        if owner.status == OwnerStatus.REJECTED:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Your account was rejected: {owner.rejection_reason or 'No reason provided'}"
            )
        
        if owner.status == OwnerStatus.SUSPENDED:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your account has been suspended"
            )
        
        # Update last login
        await self.owner_repo.update(owner.id, {"last_login_at": datetime.utcnow()})
        
        # Create token
        token_data = {
            "sub": str(owner.id),
            "email": owner.email,
            "role": "owner",
        }
        access_token = create_access_token(token_data)
        
        return OwnerTokenResponse(
            access_token=access_token,
            token_type="bearer",
            expires_in=settings.JWT_EXPIRE_MINUTES * 60,
            owner=OwnerResponse.model_validate(owner)
        )
    
    async def get_admin_by_id(self, user_id: UUID) -> Optional[User]:
        """Get admin user by ID."""
        return await self.user_repo.get_by_id(user_id)
    
    async def get_owner_by_id(self, owner_id: UUID) -> Optional[Owner]:
        """Get owner by ID."""
        return await self.owner_repo.get_by_id(owner_id)
