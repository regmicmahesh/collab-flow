"""Tests for request body size and content-type validation middleware."""

import pytest
from httpx import AsyncClient, ASGITransport

from src.main import app

pytestmark = pytest.mark.anyio


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


class TestContentTypeValidation:
    """Verify that POST/PUT/PATCH require a valid Content-Type header."""

    async def test_post_without_content_type_returns_415(self, client: AsyncClient) -> None:
        resp = await client.post("/api/v1/workflows/", content=b'{"name":"x"}')
        assert resp.status_code == 415
        assert "Content-Type header is required" in resp.json()["detail"]

    async def test_post_with_invalid_content_type_returns_415(self, client: AsyncClient) -> None:
        resp = await client.post(
            "/api/v1/workflows/",
            content=b"<xml/>",
            headers={"Content-Type": "application/xml"},
        )
        assert resp.status_code == 415
        assert "Unsupported media type" in resp.json()["detail"]

    async def test_post_with_json_content_type_passes(self, client: AsyncClient) -> None:
        # Will fail auth (401) but should NOT be blocked by the middleware.
        resp = await client.post(
            "/api/v1/workflows/",
            content=b'{"name":"test"}',
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code != 415

    async def test_get_requests_skip_content_type_check(self, client: AsyncClient) -> None:
        resp = await client.get("/health")
        assert resp.status_code == 200


class TestBodySizeLimit:
    """Verify that oversized request bodies are rejected with 413."""

    async def test_oversized_body_returns_413(self, client: AsyncClient) -> None:
        # 2 MB payload — exceeds the 1 MB limit.
        big_body = b"x" * (2 * 1024 * 1024)
        resp = await client.post(
            "/api/v1/workflows/",
            content=big_body,
            headers={
                "Content-Type": "application/json",
                "Content-Length": str(len(big_body)),
            },
        )
        assert resp.status_code == 413
        assert "too large" in resp.json()["detail"]

    async def test_body_within_limit_passes(self, client: AsyncClient) -> None:
        small_body = b'{"name": "ok"}'
        resp = await client.post(
            "/api/v1/workflows/",
            content=small_body,
            headers={"Content-Type": "application/json"},
        )
        # Should not be 413 — auth will reject (401), but that's fine.
        assert resp.status_code != 413