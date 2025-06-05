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
