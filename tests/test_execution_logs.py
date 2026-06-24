"""Tests for execution log viewer endpoints."""

import pytest
from httpx import AsyncClient, ASGITransport

from src.main import app

pytestmark = pytest.mark.anyio


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


class TestExecutionLogEndpoints:
    """Verify execution log routes exist and require auth where expected."""

    async def test_get_logs_requires_auth(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/executions/1/logs")
        assert resp.status_code == 401

    async def test_get_log_summary_requires_auth(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/executions/1/logs/summary")
        assert resp.status_code == 401

    async def test_get_single_log_requires_auth(self, client: AsyncClient) -> None:
        resp = await client.get("/api/v1/executions/1/logs/1")
        assert resp.status_code == 401

    async def test_delete_logs_endpoint_exists(self, client: AsyncClient) -> None:
        # Delete endpoint should be accessible (returns 404 for missing execution,
        # not 405 Method Not Allowed)
        resp = await client.delete("/api/v1/executions/99999/logs")
        assert resp.status_code in (404, 401)