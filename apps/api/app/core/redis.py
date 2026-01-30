import redis.asyncio as redis
from app.core.config import settings
from typing import Optional
import json

# Redis connection pool
redis_pool: Optional[redis.Redis] = None


async def get_redis() -> redis.Redis:
    """Get Redis connection."""
    global redis_pool
    if redis_pool is None:
        redis_pool = redis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
    return redis_pool


async def close_redis():
    """Close Redis connection."""
    global redis_pool
    if redis_pool:
        await redis_pool.close()
        redis_pool = None


class RedisCache:
    """Redis cache helper class."""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
    
    async def get(self, key: str) -> Optional[dict]:
        """Get a cached value."""
        data = await self.redis.get(key)
        if data:
            return json.loads(data)
        return None
    
    async def set(self, key: str, value: dict, expire: int = 3600):
        """Set a cached value with expiration in seconds."""
        await self.redis.set(key, json.dumps(value), ex=expire)
    
    async def delete(self, key: str):
        """Delete a cached value."""
        await self.redis.delete(key)
    
    async def exists(self, key: str) -> bool:
        """Check if a key exists."""
        return await self.redis.exists(key) > 0


class RedisQueue:
    """Redis queue for background jobs."""
    
    QUEUE_NAME = "armenu:jobs"
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
    
    async def enqueue(self, job_type: str, payload: dict):
        """Add a job to the queue."""
        job = {
            "type": job_type,
            "payload": payload,
        }
        await self.redis.lpush(self.QUEUE_NAME, json.dumps(job))
    
    async def dequeue(self) -> Optional[dict]:
        """Get a job from the queue (blocking)."""
        result = await self.redis.brpop(self.QUEUE_NAME, timeout=5)
        if result:
            _, data = result
            return json.loads(data)
        return None
    
    async def length(self) -> int:
        """Get queue length."""
        return await self.redis.llen(self.QUEUE_NAME)


class RateLimiter:
    """Redis-based rate limiter."""
    
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
    
    async def is_allowed(
        self,
        key: str,
        max_requests: int = 60,
        window_seconds: int = 60
    ) -> tuple[bool, int]:
        """
        Check if request is allowed based on rate limit.
        Returns (is_allowed, remaining_requests).
        """
        current = await self.redis.get(f"ratelimit:{key}")
        
        if current is None:
            await self.redis.set(f"ratelimit:{key}", 1, ex=window_seconds)
            return True, max_requests - 1
        
        current_count = int(current)
        if current_count >= max_requests:
            return False, 0
        
        await self.redis.incr(f"ratelimit:{key}")
        return True, max_requests - current_count - 1
