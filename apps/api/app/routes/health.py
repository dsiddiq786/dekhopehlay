from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text
from app.core.database import get_db
from app.core.redis import get_redis

router = APIRouter()


@router.get("/health")
async def health_check():
    """Basic health check endpoint."""
    return {"status": "healthy", "service": "ar-menu-api"}


@router.get("/health/ready")
async def readiness_check(
    db: AsyncSession = Depends(get_db)
):
    """Readiness check - verifies database and Redis connections."""
    checks = {
        "database": "unknown",
        "redis": "unknown",
    }
    
    # Check database
    try:
        await db.execute(text("SELECT 1"))
        checks["database"] = "healthy"
    except Exception as e:
        checks["database"] = f"unhealthy: {str(e)}"
    
    # Check Redis
    try:
        redis = await get_redis()
        await redis.ping()
        checks["redis"] = "healthy"
    except Exception as e:
        checks["redis"] = f"unhealthy: {str(e)}"
    
    # Overall status
    is_healthy = all(v == "healthy" for v in checks.values())
    
    return {
        "status": "healthy" if is_healthy else "unhealthy",
        "checks": checks,
    }
