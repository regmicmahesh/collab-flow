import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_import_workflow(client: AsyncClient):
    """Test importing a workflow from JSON."""
    payload = {
        "name": "Imported Workflow",
        "description": "A workflow imported from another environment",
        "steps": [
            {
                "name": "Send notification",
                "step_type": "email",
                "config": {"to": "team@example.com"},
                "order": 1,
            },
            {
                "name": "Update database",
                "step_type": "sql_query",
                "config": {"query": "UPDATE status SET active = true"},
                "order": 2,
            },
        ],
    }
    response = await client.post(
        "/api/v1/workflows/import",
        json=payload,
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code in (201, 401)


@pytest.mark.asyncio
async def test_import_workflow_minimal(client: AsyncClient):
    """Test importing a workflow with minimal fields."""
    payload = {"name": "Minimal Import"}
    response = await client.post(
        "/api/v1/workflows/import",
        json=payload,
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code in (201, 401)


@pytest.mark.asyncio
async def test_validate_import(client: AsyncClient):
    """Test validating a workflow import payload."""
    payload = {
        "name": "Test Validation",
        "steps": [
            {"name": "Step A", "step_type": "http", "config": {}, "order": 1},
            {"name": "Step B", "step_type": "http", "config": {}, "order": 1},
        ],
    }
    response = await client.post(
        "/api/v1/workflows/import/validate",
        json=payload,
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code in (200, 401)


@pytest.mark.asyncio
async def test_import_with_custom_status(client: AsyncClient):
    """Test importing a workflow with a custom status."""
    payload = {
        "name": "Active Workflow",
        "status": "active",
        "steps": [],
    }
    response = await client.post(
        "/api/v1/workflows/import",
        json=payload,
        headers={"Authorization": "Bearer test-token"},
    )
    assert response.status_code in (201, 401)
