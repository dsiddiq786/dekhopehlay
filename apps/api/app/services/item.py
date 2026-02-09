from typing import List, Optional
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status
import logging

from app.models.item import Item
from app.repositories.item import ItemRepository
from app.repositories.menu import MenuRepository
from app.services.plan_enforcement import PlanEnforcementService
from app.services.model_generation import model_generation_service
from app.schemas.item import ItemCreate, ItemUpdate

logger = logging.getLogger(__name__)


class ItemService:
    """Service for menu item management."""
    
    def __init__(self, session: AsyncSession):
        self.session = session
        self.item_repo = ItemRepository(session)
        self.menu_repo = MenuRepository(session)
        self.plan_service = PlanEnforcementService(session)
    
    async def create_item(
        self,
        owner_id: UUID,
        item_data: ItemCreate
    ) -> Item:
        """Create a new menu item with auto 3D generation."""
        # Verify menu belongs to owner
        menu = await self.menu_repo.get_by_owner_and_id(owner_id, item_data.menu_id)
        if not menu:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Menu not found"
            )
        
        # Check plan limits
        await self.plan_service.check_can_create_item(owner_id)
        
        # Determine initial 3D model status
        initial_status = "pending"
        model_url = item_data.model_url
        
        # If no model provided and auto-generate is enabled, start 3D generation
        should_generate = not model_url and getattr(item_data, 'auto_generate_3d', True)
        
        # Create item
        item = await self.item_repo.create({
            "menu_id": item_data.menu_id,
            "name": item_data.name,
            "description": item_data.description,
            "price_pkr": item_data.price_pkr,
            "category": getattr(item_data, 'category', None),  # Category for grouping
            "tags": item_data.tags,
            "specs": item_data.specs,
            "poster_url": item_data.poster_url,
            "poster_s3_key": item_data.poster_s3_key,
            "model_url": model_url,
            "model_s3_key": item_data.model_s3_key,
            "sort_order": item_data.sort_order,
            "is_active": item_data.is_active,
            "is_featured": item_data.is_featured,
            "model_processing_status": "processing" if should_generate else ("completed" if model_url else "pending"),
        })
        
        # Increment usage counter
        await self.plan_service.increment_item_count(owner_id)
        
        # Start 3D model generation in background
        if should_generate and item_data.poster_url:
            try:
                # Pass category for preset selection (FOOD_SAFE, DRINK_SAFE, etc.)
                item_category = getattr(item_data, 'category', None)
                result = await model_generation_service.generate_3d_model(
                    image_url=item_data.poster_url,
                    item_name=item_data.name,
                    item_id=item.id,
                    category=item_category,  # NEW: category-aware generation
                )
                
                # If API failed, use demo model automatically
                if result.get("status") == "failed":
                    logger.info(f"API failed, using demo 3D model for item {item.id}")
                    result = await model_generation_service._generate_placeholder(
                        image_url=item_data.poster_url,
                        item_name=item_data.name,
                    )
                
                # Update item with generation task info
                update_data = {
                    "model_generation_task_id": result.get("task_id"),
                    "model_generation_provider": result.get("provider"),
                    "model_processing_status": result.get("status", "processing"),
                    "model_generation_progress": 0 if result.get("status") != "completed" else 100,
                }
                
                if result.get("model_url"):
                    update_data["model_url"] = result["model_url"]
                    update_data["model_processing_status"] = "completed"
                    update_data["model_generation_progress"] = 100
                
                await self.item_repo.update(item.id, update_data)
                
                # Refresh item
                item = await self.item_repo.get_by_id(item.id)
                
                logger.info(f"3D generation for item {item.id}: {result}")
            except Exception as e:
                logger.exception(f"Failed to start 3D generation for item {item.id}: {e}")
                await self.item_repo.update(item.id, {
                    "model_processing_status": "failed",
                    "model_generation_error": str(e),
                })
        
        return item
    
    async def get_item(
        self,
        owner_id: UUID,
        item_id: UUID
    ) -> Item:
        """Get an item by ID (owner-isolated)."""
        item = await self.item_repo.get_by_owner_and_id(owner_id, item_id)
        if not item:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item not found"
            )
        return item
    
    async def get_items_by_menu(
        self,
        owner_id: UUID,
        menu_id: UUID,
        skip: int = 0,
        limit: int = 100,
        include_inactive: bool = False
    ) -> List[Item]:
        """Get all items for a menu."""
        # Verify menu belongs to owner
        menu = await self.menu_repo.get_by_owner_and_id(owner_id, menu_id)
        if not menu:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Menu not found"
            )
        
        return await self.item_repo.get_by_menu(
            menu_id, skip, limit, include_inactive
        )
    
    async def update_item(
        self,
        owner_id: UUID,
        item_id: UUID,
        update_data: ItemUpdate
    ) -> Item:
        """Update a menu item."""
        item = await self.get_item(owner_id, item_id)
        
        update_dict = update_data.model_dump(exclude_unset=True)
        
        # If model is being updated, reset processing status
        if "model_url" in update_dict:
            update_dict["model_processing_status"] = "pending"
            update_dict["model_url_lod_med"] = None
            update_dict["model_url_lod_low"] = None
        
        updated = await self.item_repo.update(item_id, update_dict)
        return updated
    
    async def delete_item(
        self,
        owner_id: UUID,
        item_id: UUID
    ) -> bool:
        """Delete a menu item."""
        item = await self.get_item(owner_id, item_id)
        
        # Get storage size before deleting
        storage_bytes = item.model_size_bytes or 0
        
        # Delete item
        await self.item_repo.delete(item_id)
        
        # Decrement usage counter
        await self.plan_service.decrement_item_count(owner_id)
        
        # Update storage usage
        if storage_bytes > 0:
            await self.plan_service.update_storage_usage(owner_id, -storage_bytes)
        
        return True
    
    async def reorder_items(
        self,
        owner_id: UUID,
        menu_id: UUID,
        item_orders: List[dict]  # [{"id": UUID, "sort_order": int}]
    ) -> List[Item]:
        """Reorder items in a menu."""
        # Verify menu belongs to owner
        menu = await self.menu_repo.get_by_owner_and_id(owner_id, menu_id)
        if not menu:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Menu not found"
            )
        
        # Update each item's sort order
        for order in item_orders:
            await self.item_repo.update(
                order["id"],
                {"sort_order": order["sort_order"]}
            )
        
        # Return updated items
        return await self.item_repo.get_by_menu(menu_id)
    
    async def toggle_featured(
        self,
        owner_id: UUID,
        item_id: UUID
    ) -> Item:
        """Toggle an item's featured status."""
        item = await self.get_item(owner_id, item_id)
        
        updated = await self.item_repo.update(
            item_id,
            {"is_featured": not item.is_featured}
        )
        return updated
    
    async def get_public_item(
        self,
        menu_id: UUID,
        item_id: UUID
    ) -> Item:
        """Get an item for public view."""
        item = await self.item_repo.get_by_menu_and_id(menu_id, item_id)
        if not item or not item.is_active:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Item not found"
            )
        return item

    async def check_3d_generation_status(
        self,
        owner_id: UUID,
        item_id: UUID
    ) -> Item:
        """Check and update 3D model generation status."""
        from app.core.s3 import s3_client
        import httpx
        
        item = await self.get_item(owner_id, item_id)
        
        # Only check if processing
        if item.model_processing_status != "processing":
            return item
        
        if not item.model_generation_task_id or not item.model_generation_provider:
            return item
        
        try:
            result = await model_generation_service.check_generation_status(
                task_id=item.model_generation_task_id,
                provider=item.model_generation_provider,
            )
            
            update_data = {
                "model_processing_status": result.get("status", item.model_processing_status),
                "model_generation_progress": result.get("progress", 0),
            }
            
            if result.get("status") == "completed" and result.get("model_url"):
                external_model_url = result["model_url"]
                logger.info(f"3D generation completed for item {item_id}, downloading from: {external_model_url[:100]}...")
                
                # Download the GLB file from external URL and upload to our MinIO
                try:
                    async with httpx.AsyncClient(timeout=120.0) as client:
                        model_response = await client.get(external_model_url)
                        if model_response.status_code == 200:
                            model_data = model_response.content
                            
                            # Generate S3 key for the model (use owner_id from function parameter)
                            s3_key = s3_client.generate_key(str(owner_id), "model_high", ".glb")
                            
                            # Upload to MinIO
                            await s3_client.upload_file(
                                key=s3_key,
                                data=model_data,
                                content_type="model/gltf-binary"
                            )
                            
                            # Get our own public URL (short and permanent)
                            our_model_url = s3_client.get_public_url(s3_key)
                            
                            update_data["model_url"] = our_model_url
                            update_data["model_s3_key"] = s3_key
                            update_data["model_size_bytes"] = len(model_data)
                            update_data["model_generation_progress"] = 100
                            
                            logger.info(f"3D model saved to MinIO for item {item_id}: {our_model_url}")
                        else:
                            logger.error(f"Failed to download model: HTTP {model_response.status_code}")
                            update_data["model_generation_error"] = f"Failed to download model: {model_response.status_code}"
                            
                except Exception as download_error:
                    logger.exception(f"Error downloading/saving model for item {item_id}: {download_error}")
                    update_data["model_generation_error"] = f"Download error: {str(download_error)}"
            
            # If external API failed, automatically generate a demo model
            if result.get("status") == "failed":
                logger.warning(f"3D generation failed for item {item_id}, using demo model fallback")
                
                # Generate demo model
                demo_result = await model_generation_service._generate_placeholder(
                    image_url=item.poster_url or "",
                    item_name=item.name,
                )
                
                if demo_result.get("model_url"):
                    update_data["model_url"] = demo_result["model_url"]
                    update_data["model_processing_status"] = "completed"
                    update_data["model_generation_progress"] = 100
                    update_data["model_generation_provider"] = "demo"
                    update_data["model_generation_error"] = None
                    logger.info(f"Using demo model for item {item_id}: {demo_result['model_url']}")
                else:
                    update_data["model_generation_error"] = result.get("message", "Generation failed")
            
            await self.item_repo.update(item_id, update_data)
            item = await self.item_repo.get_by_id(item_id)
            
        except Exception as e:
            logger.exception(f"Error checking 3D status for item {item_id}: {e}")
        
        return item

    async def regenerate_3d_model(
        self,
        owner_id: UUID,
        item_id: UUID,
        use_demo: bool = False
    ) -> Item:
        """Restart 3D model generation for an item."""
        item = await self.get_item(owner_id, item_id)
        
        if not item.poster_url:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Item must have a poster image for 3D generation"
            )
        
        # Reset generation state
        await self.item_repo.update(item_id, {
            "model_url": None,
            "model_processing_status": "processing",
            "model_generation_task_id": None,
            "model_generation_provider": None,
            "model_generation_progress": 0,
            "model_generation_error": None,
        })
        
        # Start new generation with category-aware preset
        try:
            result = await model_generation_service.generate_3d_model(
                image_url=item.poster_url,
                item_name=item.name,
                item_id=item.id,
                category=item.category,  # NEW: pass category for FOOD_SAFE preset
            )
            
            # If API failed, automatically use demo fallback
            if result.get("status") == "failed" or use_demo:
                logger.info(f"API generation failed, using demo model for item {item_id}")
                result = await model_generation_service._generate_placeholder(
                    image_url=item.poster_url,
                    item_name=item.name,
                )
            
            update_data = {
                "model_generation_task_id": result.get("task_id"),
                "model_generation_provider": result.get("provider"),
                "model_processing_status": result.get("status", "processing"),
            }
            
            # If we have a model URL (completed or demo), set it
            if result.get("model_url"):
                update_data["model_url"] = result["model_url"]
                update_data["model_processing_status"] = "completed"
                update_data["model_generation_progress"] = 100
            
            # If still failed, save the error message
            if result.get("status") == "failed":
                update_data["model_generation_error"] = result.get("message", result.get("error", "Generation failed"))
            
            await self.item_repo.update(item_id, update_data)
            
            logger.info(f"3D generation for item {item_id}: {result}")
            
        except Exception as e:
            logger.exception(f"Failed to restart 3D generation for item {item_id}: {e}")
            await self.item_repo.update(item_id, {
                "model_processing_status": "failed",
                "model_generation_error": str(e),
            })
        
        return await self.item_repo.get_by_id(item_id)
    
    async def get_items_generating(self) -> List[Item]:
        """Get all items with 3D generation in progress (for background worker)."""
        return await self.item_repo.get_by_processing_status("processing")
