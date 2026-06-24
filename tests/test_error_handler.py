import pytest
from unittest.mock import MagicMock, AsyncMock
from fastapi import Request

from src.middleware.error_handler import global_exception_handler, _build_debug_context


@pytest.mark.anyio
async def test_global_exception_handler_returns_500():
    """Error handler should return HTTP 500 for unhandled exceptions."""
    request = MagicMock(spec=Request)
    request.url.path = "/api/v1/workflows"
    request.method = "GET"

    exc = RuntimeError("something went wrong")
    response = await global_exception_handler(request, exc)

    assert response.status_code == 500


@pytest.mark.anyio
async def test_global_exception_handler_includes_error_id():
    """Response should include a unique error_id for log correlation."""
    request = MagicMock(spec=Request)
    request.url.path = "/api/v1/workflows"
    request.method = "GET"

    exc = ValueError("test error")
    response = await global_exception_handler(request, exc)

    import json
    body = json.loads(response.body)
    assert "error_id" in body["error"]
    assert len(body["error"]["error_id"]) == 36  # UUID format


def test_build_debug_context_includes_exception_info():
    """Debug context should contain exception type and message."""
    request = MagicMock(spec=Request)
    request.url.path = "/test"

    exc = TypeError("bad type")
    context = _build_debug_context(exc, request)

    assert context["exception_type"] == "TypeError"
    assert context["exception_message"] == "bad type"
    assert "environment" in context
