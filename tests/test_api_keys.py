import pytest
from httpx import AsyncClient, ASGITransport

from src.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_create_api_key_requires_auth(client: AsyncClient):
    """Creating an API key should require authentication."""
    response = await client.post("/api/v1/api-keys/", json={"name": "test-key"})
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_list_api_keys_requires_auth(client: AsyncClient):
    """Listing API keys should require authentication."""
    response = await client.get("/api/v1/api-keys/")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_revoke_api_key_requires_auth(client: AsyncClient):
    """Revoking an API key should require authentication."""
    response = await client.delete("/api/v1/api-keys/1")
    assert response.status_code == 401
