from typing import List, Optional
from uuid import UUID
import re
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from app.models.menu import Menu
from app.repositories.menu import MenuRepository
from app.repositories.owner import OwnerRepository
from app.services.plan_enforcement import PlanEnforcementService
from app.services.qr import QRService
from app.schemas.menu import MenuCreate, MenuUpdate


class MenuService:
    """Service for menu management."""
    
    def __init__(self, session: AsyncSession, qr_base_url: str = None):
        self.session = session
        self.menu_repo = MenuRepository(session)
        self.owner_repo = OwnerRepository(session)
        self.plan_service = PlanEnforcementService(session)
        self.qr_service = QRService(qr_base_url)
    
    def _generate_slug(self, name: str) -> str:
        """Generate a URL-safe slug from name."""
        # Convert to lowercase and replace spaces with hyphens
        slug = name.lower().strip()
        slug = re.sub(r'[^\w\s-]', '', slug)
        slug = re.sub(r'[-\s]+', '-', slug)
        return slug[:100]  # Limit length
    
    async def _ensure_unique_slug(
        self,
        slug: str,
        exclude_id: Optional[UUID] = None
    ) -> str:
        """Ensure slug is unique, append number if needed."""
        original_slug = slug
        counter = 1
        
        while await self.menu_repo.slug_exists(slug, exclude_id):
            slug = f"{original_slug}-{counter}"
            counter += 1
        
        return slug
    
    async def create_menu(
        self,
        owner_id: UUID,
        menu_data: MenuCreate
    ) -> Menu:
        """Create a new menu for an owner."""
        # Check plan limits
        await self.plan_service.check_can_create_menu(owner_id)
        
        # Generate slug
        slug = menu_data.slug or self._generate_slug(menu_data.name)
        slug = await self._ensure_unique_slug(slug)
        
        # Create menu
        menu = await self.menu_repo.create({
            "owner_id": owner_id,
            "name": menu_data.name,
            "slug": slug,
            "description": menu_data.description,
            "is_active": menu_data.is_active,
        })
        
        # Increment usage counter
        await self.plan_service.increment_menu_count(owner_id)
        
        # Generate QR code
        try:
            qr_urls = await self.qr_service.generate_menu_qr(
                menu_id=str(menu.id),
                owner_id=str(owner_id),
                slug=slug,
                business_name=(await self.owner_repo.get_by_id(owner_id)).business_name
            )
            await self.menu_repo.update(menu.id, qr_urls)
            menu = await self.menu_repo.get_by_id(menu.id)
        except Exception as e:
            # QR generation failed, but menu is created
            pass
        
        return menu
    
    async def get_menu(
        self,
        owner_id: UUID,
        menu_id: UUID
    ) -> Menu:
        """Get a menu by ID (owner-isolated)."""
        menu = await self.menu_repo.get_by_owner_and_id(owner_id, menu_id)
        if not menu:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Menu not found"
            )
        return menu
    
    async def get_menus_by_owner(
        self,
        owner_id: UUID,
        skip: int = 0,
        limit: int = 100,
        include_inactive: bool = False
    ) -> List[Menu]:
        """Get all menus for an owner."""
        return await self.menu_repo.get_by_owner(
            owner_id, skip, limit, include_inactive
        )
    
    async def get_menu_with_items(
        self,
        owner_id: UUID,
        menu_id: UUID
    ) -> Menu:
        """Get a menu with items loaded."""
        menu = await self.menu_repo.get_with_items(owner_id, menu_id)
        if not menu:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Menu not found"
            )
        return menu
    
    async def update_menu(
        self,
        owner_id: UUID,
        menu_id: UUID,
        update_data: MenuUpdate
    ) -> Menu:
        """Update a menu."""
        menu = await self.get_menu(owner_id, menu_id)
        
        update_dict = update_data.model_dump(exclude_unset=True)
        
        # Handle slug update
        if "slug" in update_dict and update_dict["slug"]:
            update_dict["slug"] = await self._ensure_unique_slug(
                update_dict["slug"],
                exclude_id=menu_id
            )
        
        updated = await self.menu_repo.update(menu_id, update_dict)
        return updated
    
    async def delete_menu(self, owner_id: UUID, menu_id: UUID) -> bool:
        """Delete a menu (and all its items)."""
        menu = await self.get_menu(owner_id, menu_id)
        
        # Delete menu (cascade deletes items)
        await self.menu_repo.delete(menu_id)
        
        # Decrement usage counter
        await self.plan_service.decrement_menu_count(owner_id)
        
        return True
    
    async def get_public_menu(self, slug: str) -> Menu:
        """Get a public menu by slug (for customers)."""
        menu = await self.menu_repo.get_by_slug_with_items(slug)
        if not menu:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Menu not found"
            )
        return menu
    
    async def regenerate_qr(
        self,
        owner_id: UUID,
        menu_id: UUID
    ) -> Menu:
        """Regenerate QR code for a menu."""
        menu = await self.get_menu(owner_id, menu_id)
        owner = await self.owner_repo.get_by_id(owner_id)
        
        qr_urls = await self.qr_service.generate_menu_qr(
            menu_id=str(menu.id),
            owner_id=str(owner_id),
            slug=menu.slug,
            business_name=owner.business_name
        )
        
        await self.menu_repo.update(menu.id, qr_urls)
        return await self.menu_repo.get_by_id(menu.id)
