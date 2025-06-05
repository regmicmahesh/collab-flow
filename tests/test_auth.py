import pytest


@pytest.mark.asyncio
async def test_register_user(client):
    """Should register a new user and return user data."""
    response = await client.post("/api/v1/auth/register", json={
        "email": "test@example.com",
        "password": "securepassword123",
        "name": "Test User",
    })
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "test@example.com"
    assert "id" in data


@pytest.mark.asyncio
async def test_register_duplicate_email(client):
    """Should reject duplicate email registration."""
    user_data = {"email": "dupe@example.com", "password": "password123", "name": "User"}
    await client.post("/api/v1/auth/register", json=user_data)
    response = await client.post("/api/v1/auth/register", json=user_data)
    assert response.status_code == 400
