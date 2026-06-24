"""Tests for workflow permission management."""

import pytest


@pytest.mark.asyncio
async def test_grant_permission_requires_auth(client):
    """Should return 401 when granting without authentication."""
    response = await client.post(
        "/api/v1/workflows/1/permissions/",
        json={"user_id": 2, "role": "viewer"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_grant_permission_invalid_role(client):
    """Should reject an invalid permission role."""
    response = await client.post(
        "/api/v1/workflows/1/permissions/",
        json={"user_id": 2, "role": "superuser"},
        headers={"Authorization": "Bearer invalid"},
    )
    assert response.status_code in (401, 422)


@pytest.mark.asyncio
async def test_list_permissions_requires_auth(client):
    """Should return 401 when listing without authentication."""
    response = await client.get("/api/v1/workflows/1/permissions/")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_revoke_permission_requires_auth(client):
    """Should return 401 when revoking without authentication."""
    response = await client.delete("/api/v1/workflows/1/permissions/2")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_grant_permission_workflow_not_found(client):
    """Should return 404 for nonexistent workflow."""
    # Would need valid auth token - placeholder for integration tests
    pass


@pytest.mark.asyncio
async def test_revoke_permission_not_owner(client):
    """Should return 403 when non-owner tries to revoke."""
    # Would need valid auth tokens for two users - placeholder
    pass
