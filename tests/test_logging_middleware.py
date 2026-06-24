"""Logging middleware unit tests."""

import pytest
from httpx import ASGITransport, AsyncClient
from starlette.applications import Starlette
from starlette.responses import PlainTextResponse
from starlette.routing import Route

from src.middleware.logging import LoggingMiddleware


async def _ok(_request):  # type: ignore[no-untyped-def]
    return PlainTextResponse("ok")


@pytest.mark.asyncio
async def test_logging_middleware_passes_through() -> None:
    app = Starlette(routes=[Route("/", _ok)])
    app.add_middleware(LoggingMiddleware)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.get("/")
    assert response.status_code == 200
    assert response.text == "ok"
