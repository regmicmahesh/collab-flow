import pytest


@pytest.mark.asyncio
async def test_bulk_delete_requires_auth(client):
    """Bulk delete should require authentication."""
    response = await client.post("/api/v1/workflows/bulk/delete", json={
        "workflow_ids": [1, 2, 3],
    })
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_bulk_status_requires_auth(client):
    """Bulk status update should require authentication."""
    response = await client.post("/api/v1/workflows/bulk/status", json={
        "workflow_ids": [1, 2],
        "status": "active",
    })
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_bulk_delete_empty_list(client):
    """Should reject empty workflow ID list."""
    response = await client.post("/api/v1/workflows/bulk/delete", json={
        "workflow_ids": [],
    })
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_bulk_status_empty_list(client):
    """Should reject empty workflow ID list."""
    response = await client.post("/api/v1/workflows/bulk/status", json={
        "workflow_ids": [],
        "status": "active",
    })
    assert response.status_code == 422
