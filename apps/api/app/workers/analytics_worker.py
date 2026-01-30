"""
Background worker for analytics event processing.
Run with: python -m app.workers.analytics_worker
"""
import asyncio
import json
from typing import List

from app.core.redis import get_redis, RedisQueue
from app.core.database import AsyncSessionLocal
from app.repositories.analytics import AnalyticsRepository


class AnalyticsWorker:
    """Background worker for batch processing analytics events."""
    
    BATCH_SIZE = 100
    FLUSH_INTERVAL = 5  # seconds
    
    def __init__(self):
        self.running = True
        self.buffer: List[dict] = []
    
    async def flush_buffer(self):
        """Flush buffered events to database."""
        if not self.buffer:
            return
        
        events_to_insert = self.buffer.copy()
        self.buffer.clear()
        
        try:
            async with AsyncSessionLocal() as session:
                analytics_repo = AnalyticsRepository(session)
                count = await analytics_repo.bulk_create(events_to_insert)
                await session.commit()
                print(f"Inserted {count} analytics events")
        except Exception as e:
            print(f"Failed to insert events: {e}")
            # Re-add to buffer for retry
            self.buffer.extend(events_to_insert)
    
    async def process_job(self, job: dict):
        """Process a single analytics job."""
        job_type = job.get("type")
        payload = job.get("payload", {})
        
        if job_type != "analytics_event":
            return
        
        self.buffer.append(payload)
        
        if len(self.buffer) >= self.BATCH_SIZE:
            await self.flush_buffer()
    
    async def run(self):
        """Main worker loop."""
        print("Analytics worker starting...")
        
        redis = await get_redis()
        queue = RedisQueue(redis)
        queue.QUEUE_NAME = "armenu:analytics"
        
        last_flush = asyncio.get_event_loop().time()
        
        while self.running:
            try:
                job = await queue.dequeue()
                if job:
                    await self.process_job(job)
                
                # Periodic flush
                current_time = asyncio.get_event_loop().time()
                if current_time - last_flush >= self.FLUSH_INTERVAL:
                    await self.flush_buffer()
                    last_flush = current_time
                    
            except Exception as e:
                print(f"Worker error: {e}")
                await asyncio.sleep(5)
        
        # Final flush
        await self.flush_buffer()
        print("Analytics worker stopped")
    
    def stop(self):
        """Stop the worker."""
        self.running = False


async def main():
    """Entry point for the worker."""
    worker = AnalyticsWorker()
    
    try:
        await worker.run()
    except KeyboardInterrupt:
        worker.stop()


if __name__ == "__main__":
    asyncio.run(main())
