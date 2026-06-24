"""Tests for SecurityHeadersMiddleware (CF-388)."""

import pytest
from httpx import ASGITransport, AsyncClient
from fastapi import FastAPI

from src.middleware.security_headers import SecurityHeadersMiddleware


def _create_app(**kwargs: object) -> FastAPI:
    """Return a minimal FastAPI app with SecurityHeadersMiddleware."""
    app = FastAPI()
    app.add_middleware(SecurityHeadersMiddleware, **kwargs)  # type: ignore[arg-type]

    @app.get("/ping")
    async def ping() -> dict[str, str]:
        return {"pong": "ok"}

    return app


@pytest.fixture
def app() -> FastAPI:
    return _create_app()


@pytest.fixture
async def client(app: FastAPI) -> AsyncClient:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c  # type: ignore[misc]


@pytest.mark.asyncio
async def test_default_security_headers_present(client: AsyncClient) -> None:
    """All default security headers should be set on a normal response."""
    resp = await client.get("/ping")
    assert resp.status_code == 200

    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
    assert "max-age=" in resp.headers["Strict-Transport-Security"]
    assert resp.headers["X-XSS-Protection"] == "1; mode=block"
    assert resp.headers["Referrer-Policy"] == "strict-origin-when-cross-origin"
    assert "default-src" in resp.headers["Content-Security-Policy"]


@pytest.mark.asyncio
async def test_custom_headers_override() -> None:
    """Callers should be able to override defaults via custom_headers kwarg."""
    app = _create_app(custom_headers={"X-Frame-Options": "SAMEORIGIN"})
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/ping")
    assert resp.headers["X-Frame-Options"] == "SAMEORIGIN"


@pytest.mark.asyncio
async def test_does_not_overwrite_existing_response_headers() -> None:
    """If a route sets a header, middleware should not clobber it."""
    app = FastAPI()
    app.add_middleware(SecurityHeadersMiddleware)

    @app.get("/custom")
    async def custom() -> dict[str, str]:
        from starlette.responses import JSONResponse

        resp = JSONResponse({"ok": True})
        resp.headers["X-Frame-Options"] = "SAMEORIGIN"
        return resp  # type: ignore[return-value]

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/custom")
    # The route-level header wins; middleware does not overwrite.
    assert resp.headers["X-Frame-Options"] == "SAMEORIGIN"


@pytest.mark.asyncio
async def test_headers_present_on_error_responses(client: AsyncClient) -> None:
    """Security headers should appear even on 404 / error responses."""
    resp = await client.get("/nonexistent")
    assert resp.status_code == 404
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"
