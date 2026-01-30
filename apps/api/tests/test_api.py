import pytest
from httpx import AsyncClient

from app.core.security import create_access_token


@pytest.mark.asyncio
async def test_health_check(client: AsyncClient):
    """Test health check endpoint."""
    response = await client.get("/api/health")
    
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"


@pytest.mark.asyncio
async def test_root_endpoint(client: AsyncClient):
    """Test root endpoint."""
    response = await client.get("/")
    
    assert response.status_code == 200
    data = response.json()
    assert "name" in data
    assert "version" in data


@pytest.mark.asyncio
async def test_admin_login_success(client: AsyncClient, test_admin):
    """Test successful admin login."""
    response = await client.post(
        "/api/auth/admin/login",
        json={
            "email": "testadmin@test.com",
            "password": "testpass123"
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert "user" in data


@pytest.mark.asyncio
async def test_admin_login_wrong_password(client: AsyncClient, test_admin):
    """Test admin login with wrong password."""
    response = await client.post(
        "/api/auth/admin/login",
        json={
            "email": "testadmin@test.com",
            "password": "wrongpassword"
        }
    )
    
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_owner_signup(client: AsyncClient):
    """Test owner signup."""
    response = await client.post(
        "/api/auth/owner/signup",
        json={
            "email": "newowner@test.com",
            "password": "password123",
            "business_name": "New Restaurant",
            "phone": "+92 300 1234567"
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "newowner@test.com"
    assert data["status"] == "pending"


@pytest.mark.asyncio
async def test_owner_login_pending_status(client: AsyncClient):
    """Test that pending owner cannot login."""
    # First signup
    await client.post(
        "/api/auth/owner/signup",
        json={
            "email": "pending@test.com",
            "password": "password123",
            "business_name": "Pending Restaurant",
            "phone": "+92 300 1234567"
        }
    )
    
    # Try to login
    response = await client.post(
        "/api/auth/owner/login",
        json={
            "email": "pending@test.com",
            "password": "password123"
        }
    )
    
    assert response.status_code == 403
    assert "pending approval" in response.json()["detail"]


@pytest.mark.asyncio
async def test_owner_login_approved(client: AsyncClient, test_owner):
    """Test approved owner can login."""
    response = await client.post(
        "/api/auth/owner/login",
        json={
            "email": "testowner@test.com",
            "password": "testpass123"
        }
    )
    
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert "owner" in data


@pytest.mark.asyncio
async def test_owner_profile_requires_auth(client: AsyncClient):
    """Test that owner profile requires authentication."""
    response = await client.get("/api/owner/profile")
    
    assert response.status_code == 403  # No auth header


@pytest.mark.asyncio
async def test_owner_profile_with_auth(client: AsyncClient, test_owner):
    """Test getting owner profile with authentication."""
    token = create_access_token({
        "sub": str(test_owner.id),
        "email": test_owner.email,
        "role": "owner"
    })
    
    response = await client.get(
        "/api/owner/profile",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == test_owner.email
    assert data["business_name"] == test_owner.business_name


@pytest.mark.asyncio
async def test_admin_list_plans(client: AsyncClient, test_admin, test_plan):
    """Test admin listing plans."""
    token = create_access_token({
        "sub": str(test_admin.id),
        "email": test_admin.email,
        "role": "super_admin"
    })
    
    response = await client.get(
        "/api/admin/plans",
        headers={"Authorization": f"Bearer {token}"}
    )
    
    assert response.status_code == 200
    data = response.json()
    assert len(data) >= 1


@pytest.mark.asyncio
async def test_public_menu_not_found(client: AsyncClient):
    """Test accessing non-existent public menu."""
    response = await client.get("/api/public/menus/nonexistent-slug")
    
    assert response.status_code == 404


@pytest.mark.asyncio
async def test_analytics_event_invalid_type(client: AsyncClient):
    """Test analytics event with invalid type."""
    response = await client.post(
        "/api/analytics/events",
        json={
            "event_type": "invalid_event_type",
            "menu_id": "00000000-0000-0000-0000-000000000000"
        }
    )
    
    assert response.status_code == 400
    assert "Invalid event type" in response.json()["detail"]
