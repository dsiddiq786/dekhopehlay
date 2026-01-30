import pytest
import asyncio
from typing import AsyncGenerator
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from app.main import app
from app.core.database import Base, get_db
from app.core.security import get_password_hash
from app.models.user import User
from app.models.plan import Plan
from app.models.owner import Owner, OwnerStatus
import uuid

# Test database URL
TEST_DATABASE_URL = "postgresql+asyncpg://postgres:postgres@localhost:5432/armenu_test"

# Create test engine
test_engine = create_async_engine(TEST_DATABASE_URL, echo=False)
TestSessionLocal = async_sessionmaker(test_engine, class_=AsyncSession, expire_on_commit=False)


@pytest.fixture(scope="session")
def event_loop():
    """Create event loop for tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create a test database session."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async with TestSessionLocal() as session:
        yield session
        await session.rollback()
    
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Create a test client with database override."""
    async def override_get_db():
        yield db_session
    
    app.dependency_overrides[get_db] = override_get_db
    
    async with AsyncClient(app=app, base_url="http://test") as client:
        yield client
    
    app.dependency_overrides.clear()


@pytest.fixture
async def test_admin(db_session: AsyncSession) -> User:
    """Create a test admin user."""
    admin = User(
        id=uuid.uuid4(),
        email="testadmin@test.com",
        password_hash=get_password_hash("testpass123"),
        full_name="Test Admin",
        is_active=True,
        is_super_admin=True,
    )
    db_session.add(admin)
    await db_session.commit()
    await db_session.refresh(admin)
    return admin


@pytest.fixture
async def test_plan(db_session: AsyncSession) -> Plan:
    """Create a test plan."""
    plan = Plan(
        id=uuid.uuid4(),
        name="Test Plan",
        description="Test plan for testing",
        max_menus=5,
        max_items_total=50,
        max_storage_mb=1000,
        max_model_size_mb=20,
        analytics_retention_days=30,
        model_quality_tier="standard",
        price_pkr=1000,
        is_active=True,
        is_default=True,
    )
    db_session.add(plan)
    await db_session.commit()
    await db_session.refresh(plan)
    return plan


@pytest.fixture
async def test_owner(db_session: AsyncSession, test_plan: Plan) -> Owner:
    """Create a test owner."""
    owner = Owner(
        id=uuid.uuid4(),
        email="testowner@test.com",
        password_hash=get_password_hash("testpass123"),
        business_name="Test Restaurant",
        category="Restaurant",
        phone="+92 300 1234567",
        plan_id=test_plan.id,
        status=OwnerStatus.APPROVED,
        current_menus=0,
        current_items=0,
        current_storage_mb=0,
    )
    db_session.add(owner)
    await db_session.commit()
    await db_session.refresh(owner)
    return owner
