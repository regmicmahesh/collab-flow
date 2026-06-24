import pytest
from httpx import AsyncClient, ASGITransport

from src.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_list_templates_public(client: AsyncClient):
    """Template listing should be accessible without auth."""
    response = await client.get("/api/v1/templates/")
    # Should not return 401 — templates are public
    assert response.status_code != 401


@pytest.mark.asyncio
async def test_publish_template_requires_auth(client: AsyncClient):
    """Publishing a template should require authentication."""
    response = await client.post(
        "/api/v1/templates/",
        json={"workflow_id": 1, "name": "Test Template"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_use_template_requires_auth(client: AsyncClient):
    """Using a template should require authentication."""
    response = await client.post(
        "/api/v1/templates/1/use",
        json={"name": "My Workflow"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_nonexistent_template(client: AsyncClient):
    """Getting a non-existent template should return 404."""
    response = await client.get("/api/v1/templates/99999")
    assert response.status_code == 404
