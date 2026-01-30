"""
Background worker for model optimization.
Run with: python -m app.workers.model_optimizer
"""
import asyncio
import json
from uuid import UUID

from app.core.redis import get_redis, RedisQueue
from app.core.s3 import s3_client
from app.core.database import AsyncSessionLocal
from app.repositories.item import ItemRepository
from app.repositories.asset import AssetRepository
from app.models.asset import AssetType


class ModelOptimizer:
    """Background worker for optimizing 3D models."""
    
    def __init__(self):
        self.running = True
    
    async def process_job(self, job: dict) -> bool:
        """Process a single model optimization job."""
        job_type = job.get("type")
        payload = job.get("payload", {})
        
        if job_type != "optimize_model":
            print(f"Unknown job type: {job_type}")
            return False
        
        try:
            item_id = UUID(payload["item_id"])
            owner_id = UUID(payload["owner_id"])
            s3_key = payload["s3_key"]
            
            print(f"Processing model optimization for item {item_id}")
            
            # Download model
            model_data = await s3_client.download_file(s3_key)
            
            # For MVP, we just mark the model as processed
            # In production, you would use trimesh or pygltflib to:
            # 1. Validate the model
            # 2. Generate LOD variants
            # 3. Compress textures
            # 4. Upload optimized versions
            
            # Update item status
            async with AsyncSessionLocal() as session:
                item_repo = ItemRepository(session)
                await item_repo.update_model_status(
                    item_id=item_id,
                    status="completed",
                    # In production, set these to actual LOD URLs
                    model_url_lod_med=None,
                    model_url_lod_low=None,
                )
                await session.commit()
            
            print(f"Model optimization completed for item {item_id}")
            return True
            
        except Exception as e:
            print(f"Model optimization failed: {e}")
            
            # Update status to failed
            try:
                item_id = UUID(payload["item_id"])
                async with AsyncSessionLocal() as session:
                    item_repo = ItemRepository(session)
                    await item_repo.update_model_status(
                        item_id=item_id,
                        status="failed"
                    )
                    await session.commit()
            except Exception:
                pass
            
            return False
    
    async def run(self):
        """Main worker loop."""
        print("Model optimizer worker starting...")
        
        redis = await get_redis()
        queue = RedisQueue(redis)
        
        while self.running:
            try:
                job = await queue.dequeue()
                if job:
                    await self.process_job(job)
            except Exception as e:
                print(f"Worker error: {e}")
                await asyncio.sleep(5)
        
        print("Model optimizer worker stopped")
    
    def stop(self):
        """Stop the worker."""
        self.running = False


async def main():
    """Entry point for the worker."""
    worker = ModelOptimizer()
    
    try:
        await worker.run()
    except KeyboardInterrupt:
        worker.stop()


if __name__ == "__main__":
    asyncio.run(main())
