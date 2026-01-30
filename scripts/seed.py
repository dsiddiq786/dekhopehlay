"""
Seed script for initial data.
Run with: python -m scripts.seed
"""
import asyncio
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'apps', 'api'))

from app.core.database import AsyncSessionLocal
from app.core.security import get_password_hash
from app.models.user import User
from app.models.plan import Plan
from app.models.owner import Owner, OwnerStatus
import uuid


async def seed_admin():
    """Create default super admin user."""
    async with AsyncSessionLocal() as session:
        # Check if admin exists
        from sqlalchemy import select
        result = await session.execute(
            select(User).where(User.email == "admin@armenu.pk")
        )
        existing = result.scalar_one_or_none()
        
        if existing:
            print("Admin user already exists")
            return
        
        admin = User(
            id=uuid.uuid4(),
            email="admin@armenu.pk",
            password_hash=get_password_hash("admin123"),
            full_name="Super Admin",
            is_active=True,
            is_super_admin=True,
        )
        session.add(admin)
        await session.commit()
        print("Created admin user: admin@armenu.pk / admin123")


async def seed_plans():
    """Create default subscription plans."""
    plans_data = [
        {
            "name": "Standard",
            "description": "Perfect for small restaurants and cafes",
            "max_menus": 2,
            "max_items_total": 20,
            "max_storage_mb": 500,
            "max_model_size_mb": 10,
            "analytics_retention_days": 30,
            "model_quality_tier": "standard",
            "price_pkr": 2999,
            "is_default": True,
            "sort_order": 1,
        },
        {
            "name": "Gold",
            "description": "Ideal for growing businesses with multiple menus",
            "max_menus": 5,
            "max_items_total": 100,
            "max_storage_mb": 2048,
            "max_model_size_mb": 25,
            "analytics_retention_days": 90,
            "model_quality_tier": "high",
            "price_pkr": 5999,
            "is_default": False,
            "sort_order": 2,
        },
        {
            "name": "Premium",
            "description": "Full-featured solution for restaurant chains",
            "max_menus": 20,
            "max_items_total": 500,
            "max_storage_mb": 10240,
            "max_model_size_mb": 50,
            "analytics_retention_days": 365,
            "model_quality_tier": "ultra",
            "price_pkr": 14999,
            "is_default": False,
            "sort_order": 3,
        },
    ]
    
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        
        for plan_data in plans_data:
            result = await session.execute(
                select(Plan).where(Plan.name == plan_data["name"])
            )
            existing = result.scalar_one_or_none()
            
            if existing:
                print(f"Plan '{plan_data['name']}' already exists")
                continue
            
            plan = Plan(id=uuid.uuid4(), **plan_data)
            session.add(plan)
            print(f"Created plan: {plan_data['name']}")
        
        await session.commit()


async def seed_demo_owner():
    """Create a demo owner for testing."""
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select
        
        # Check if demo owner exists
        result = await session.execute(
            select(Owner).where(Owner.email == "demo@restaurant.pk")
        )
        existing = result.scalar_one_or_none()
        
        if existing:
            print("Demo owner already exists")
            return
        
        # Get default plan
        result = await session.execute(
            select(Plan).where(Plan.is_default == True)
        )
        default_plan = result.scalar_one_or_none()
        
        owner = Owner(
            id=uuid.uuid4(),
            email="demo@restaurant.pk",
            password_hash=get_password_hash("demo123"),
            business_name="Demo Restaurant",
            category="Restaurant",
            phone="+92 300 1234567",
            whatsapp="+92 300 1234567",
            address="123 Food Street, Lahore, Pakistan",
            payment_account="03001234567",
            plan_id=default_plan.id if default_plan else None,
            status=OwnerStatus.APPROVED,
            current_menus=0,
            current_items=0,
            current_storage_mb=0,
        )
        session.add(owner)
        await session.commit()
        print("Created demo owner: demo@restaurant.pk / demo123")


async def main():
    """Run all seed functions."""
    print("Seeding database...")
    await seed_admin()
    await seed_plans()
    await seed_demo_owner()
    print("Seeding complete!")


if __name__ == "__main__":
    asyncio.run(main())
