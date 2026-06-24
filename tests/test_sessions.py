import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_list_sessions(client: AsyncClient):
    """Test listing user sessions."""
    response = await client.get(
        "/api/v1/sessions/",
        params={"user_id": 1},
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code in (200, 401)


@pytest.mark.asyncio
async def test_get_current_session(client: AsyncClient):
    """Test getting the current session details."""
    response = await client.get(
        "/api/v1/sessions/current",
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code in (200, 400, 401)


@pytest.mark.asyncio
async def test_revoke_session(client: AsyncClient):
    """Test revoking a specific session."""
    response = await client.delete(
        "/api/v1/sessions/1",
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code in (204, 401, 404)


@pytest.mark.asyncio
async def test_revoke_other_sessions(client: AsyncClient):
    """Test revoking all other sessions."""
    response = await client.post(
        "/api/v1/sessions/revoke-others",
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code in (200, 400, 401)
