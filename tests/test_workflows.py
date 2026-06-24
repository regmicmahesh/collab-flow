import pytest


@pytest.mark.asyncio
async def test_create_workflow_requires_auth(client):
    """Should return 401 without authentication."""
    response = await client.post(
        "/api/v1/workflows/",
        json={"name": "Test Workflow"},
    )
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_list_workflows_requires_auth(client):
    response = await client.get("/api/v1/workflows/")
    assert response.status_code == 401
