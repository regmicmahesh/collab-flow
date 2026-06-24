import pytest
from httpx import AsyncClient, ASGITransport

from src.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest.mark.asyncio
async def test_list_audit_logs_requires_auth(client: AsyncClient):
    """Listing audit logs should require authentication."""
    response = await client.get("/api/v1/audit-logs/")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_get_audit_log_requires_auth(client: AsyncClient):
    """Getting an audit log entry should require authentication."""
    response = await client.get("/api/v1/audit-logs/1")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_delete_audit_log_requires_auth(client: AsyncClient):
    """Deleting an audit log entry should require authentication."""
    response = await client.delete("/api/v1/audit-logs/1")
    assert response.status_code == 401
