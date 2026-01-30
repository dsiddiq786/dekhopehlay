from fastapi import APIRouter
from app.routes import auth, admin, owner, public, analytics, health, settings

api_router = APIRouter()

# Include all routes
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(admin.router, prefix="/admin", tags=["Admin"])
api_router.include_router(owner.router, prefix="/owner", tags=["Owner"])
api_router.include_router(public.router, prefix="/public", tags=["Public"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["Analytics"])
api_router.include_router(settings.router, tags=["Settings"])
