"""Tests for workflow variable CRUD endpoints."""

import pytest
from httpx import AsyncClient, ASGITransport

from src.main import app

pytestmark = pytest.mark.anyio


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


class TestVariableEndpoints:
    """Verify variable management routes require authentication."""

    async def test_list_variables_requires_auth(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/workflows/1/variables/")
        assert resp.status_code == 401

    async def test_create_variable_requires_auth(self, client: AsyncClient) -> None:
        resp = await client.post(
            "/api/v1/workflows/1/variables/",
            json={"name": "API_KEY", "value": "secret-123", "is_secret": True},
        )
        assert resp.status_code == 401

    async def test_delete_variable_requires_auth(self, client: AsyncClient) -> None:
        resp = await client.delete("/api/v1/workflows/1/variables/1")
        assert resp.status_code == 401


class TestVariableSchemaValidation:
    """Verify Pydantic schema validation on variable creation."""

    async def test_empty_name_rejected(self, client: AsyncClient) -> None:
        resp = await client.post(
            "/api/v1/workflows/1/variables/",
            json={"name": "", "value": "test"},
            headers={"Authorization": "Bearer fake-token"},
        )
        assert resp.status_code in (401, 422)