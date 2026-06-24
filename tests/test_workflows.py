import pytest


@pytest.mark.asyncio
async def test_create_workflow_requires_auth(client):
    """Should return 401 without authentication."""
    response = await client.post("/api/v1/workflows/", json={
        "name": "Test Workflow",
    })
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_list_workflows_empty(client):
    """Should return empty list for new user."""
    # This would need auth setup - placeholder
    pass


@pytest.mark.asyncio
async def test_share_workflow_requires_auth(client):
    """Sharing should require authentication."""
    response = await client.post("/api/v1/workflows/1/share")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_shared_workflow_invalid_token(client):
    """Invalid share token should return 404."""
    response = await client.get("/api/v1/workflows/shared/nonexistent")
    # No auth needed for shared endpoint — tokens are the access control
    assert response.status_code in (404, 422)


@pytest.mark.asyncio
async def test_revoke_shares_requires_auth(client):
    """Revoking shares should require authentication."""
    response = await client.delete("/api/v1/workflows/1/share")
    assert response.status_code == 401
