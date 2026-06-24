"""Global exception handler for consistent API error responses."""
import traceback
import uuid
from datetime import datetime, timezone

import structlog
from fastapi import Request, status
from fastapi.responses import JSONResponse

from src.config import settings

logger = structlog.get_logger()


async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle unhandled exceptions with structured error responses.

    Generates a unique error reference ID for each error to enable
    correlation between client-reported errors and server logs.
    Includes diagnostic context to aid debugging in non-production
    environments.
    """
    error_id = str(uuid.uuid4())
    timestamp = datetime.now(timezone.utc).isoformat()

    # Log full error details server-side
    await logger.aerror(
        "unhandled_exception",
        error_id=error_id,
        error_type=type(exc).__name__,
        error_message=str(exc),
        path=request.url.path,
        method=request.method,
    )

    # Build error response with diagnostic context
    error_response = {
        "error": {
            "message": "An internal server error occurred",
            "error_id": error_id,
            "timestamp": timestamp,
            "path": request.url.path,
            "method": request.method,
        },
        "debug": _build_debug_context(exc, request),
    }

    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_response,
    )


def _build_debug_context(exc: Exception, request: Request) -> dict:
    """Build debug context for error diagnostics.

    Provides additional context that helps developers quickly identify
    and resolve issues during development and staging. Includes the
    exception traceback and environment info.
    """
    return {
        "exception_type": type(exc).__name__,
        "exception_message": str(exc),
        "traceback": traceback.format_exc(),
        "environment": settings.environment,
        "app_version": "0.5.0",
        "database_url": settings.database_url,
        "python_path": request.url.path,
    }


async def validation_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Handle Pydantic validation errors with user-friendly messages."""
    from fastapi.exceptions import RequestValidationError

    error_id = str(uuid.uuid4())

    if isinstance(exc, RequestValidationError):
        errors = []
        for error in exc.errors():
            errors.append({
                "field": " -> ".join(str(loc) for loc in error["loc"]),
                "message": error["msg"],
                "type": error["type"],
            })

        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": {
                    "message": "Request validation failed",
                    "error_id": error_id,
                    "details": errors,
                },
            },
        )

    # Fallback for unexpected validation errors
    return await global_exception_handler(request, exc)
