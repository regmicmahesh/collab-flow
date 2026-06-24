"""Request body size and content-type validation middleware.

Hardens the API against oversized payloads and incorrect content types
by enforcing limits early in the request lifecycle.

Ticket: CF-391
"""

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

logger = structlog.get_logger()

# 1 MB limit — configurable per-deployment via Settings if needed later.
MAX_BODY_SIZE_BYTES: int = 1_048_576  # 1 MB

# HTTP methods that carry a request body.
_BODY_METHODS: frozenset[str] = frozenset({"POST", "PUT", "PATCH"})

# Accepted content types for body-bearing requests.
# We normalise to lowercase and strip parameters (e.g. charset).
_ALLOWED_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "application/json",
        "multipart/form-data",
        "application/x-www-form-urlencoded",
    }
)


class RequestValidationMiddleware(BaseHTTPMiddleware):
    """Reject requests that exceed size limits or use unsupported content types.

    Returns:
        413 Payload Too Large  – body exceeds ``MAX_BODY_SIZE_BYTES``.
        415 Unsupported Media Type – content-type not in the allow-list for
            POST / PUT / PATCH requests.
    """

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        if request.method in _BODY_METHODS:
            # --- Content-Type check -------------------------------------------
            content_type = (request.headers.get("content-type") or "").lower().split(";")[0].strip()
            if not content_type:
                await logger.awarning(
                    "missing_content_type",
                    method=request.method,
                    path=request.url.path,
                )
                return JSONResponse(
                    status_code=415,
                    content={
                        "detail": "Content-Type header is required for "
                        f"{request.method} requests.",
                    },
                )

            if content_type not in _ALLOWED_CONTENT_TYPES:
                await logger.awarning(
                    "unsupported_content_type",
                    method=request.method,
                    path=request.url.path,
                    content_type=content_type,
                )
                return JSONResponse(
                    status_code=415,
                    content={
                        "detail": f"Unsupported media type '{content_type}'. "
                        f"Accepted: {', '.join(sorted(_ALLOWED_CONTENT_TYPES))}.",
                    },
                )

            # --- Body size check ----------------------------------------------
            content_length = request.headers.get("content-length")
            if content_length is not None:
                try:
                    if int(content_length) > MAX_BODY_SIZE_BYTES:
                        await logger.awarning(
                            "request_too_large",
                            method=request.method,
                            path=request.url.path,
                            content_length=int(content_length),
                            max_bytes=MAX_BODY_SIZE_BYTES,
                        )
                        return JSONResponse(
                            status_code=413,
                            content={
                                "detail": f"Request body too large. "
                                f"Maximum size is {MAX_BODY_SIZE_BYTES} bytes.",
                            },
                        )
                except ValueError:
                    # Malformed Content-Length; let the server handle it.
                    pass

            # For chunked/streaming requests without Content-Length we read
            # the body and enforce the limit manually.
            if content_length is None:
                body = await request.body()
                if len(body) > MAX_BODY_SIZE_BYTES:
                    await logger.awarning(
                        "request_too_large_streaming",
                        method=request.method,
                        path=request.url.path,
                        body_size=len(body),
                        max_bytes=MAX_BODY_SIZE_BYTES,
                    )
                    return JSONResponse(
                        status_code=413,
                        content={
                            "detail": f"Request body too large. "
                            f"Maximum size is {MAX_BODY_SIZE_BYTES} bytes.",
                        },
                    )

        return await call_next(request)