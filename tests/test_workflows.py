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
async def test_export_workflow_requires_auth(client):
    """Should return 401 without authentication."""
    response = await client.post("/api/v1/workflows/1/export")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_export_workflow_yaml_requires_auth(client):
    """Should return 401 without authentication."""
    response = await client.post("/api/v1/workflows/1/export/yaml")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_export_workflow_returns_json(client):
    """Export endpoint should return workflow data as JSON."""
    # Would need full DB + auth setup - placeholder
    pass


@pytest.mark.asyncio
async def test_export_workflow_yaml_content_type(client):
    """YAML export should return text/yaml content type."""
    # Would need full DB + auth setup - placeholder
    pass
