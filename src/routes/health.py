import os
import sys
import time
from importlib.metadata import version as pkg_version

import psutil
from fastapi import APIRouter
from sqlalchemy import text

from src.config import settings
from src.database import engine

router = APIRouter(tags=["health"])

_start_time = time.monotonic()


def _get_uptime_seconds() -> float:
    """Calculate process uptime in seconds."""
    return round(time.monotonic() - _start_time, 2)


def _get_memory_usage() -> dict:
    """Get current process memory usage."""
    process = psutil.Process(os.getpid())
    mem_info = process.memory_info()
    return {
        "rss_mb": round(mem_info.rss / 1024 / 1024, 2),
        "vms_mb": round(mem_info.vms / 1024 / 1024, 2),
        "percent": round(process.memory_percent(), 2),
    }


def _get_dependency_versions() -> dict:
    """Get versions of key dependencies."""
    deps = ["fastapi", "sqlalchemy", "pydantic", "uvicorn", "structlog"]
    versions = {}
    for dep in deps:
        try:
            versions[dep] = pkg_version(dep)
        except Exception:
            versions[dep] = "unknown"
    return versions


@router.get("/health")
async def health_check() -> dict:
    """Health check endpoint."""
    return {"status": "healthy", "version": "0.5.0"}


@router.get("/health/details")
async def detailed_health() -> dict:
    """Detailed health check with system information.

    Provides memory usage, uptime, Python version, and dependency
    versions for monitoring and debugging purposes.
    """
    return {
        "status": "healthy",
        "version": "0.5.0",
        "environment": settings.environment,
        "python_version": sys.version,
        "uptime_seconds": _get_uptime_seconds(),
        "memory": _get_memory_usage(),
        "dependencies": _get_dependency_versions(),
        "database_url": os.getenv("DATABASE_URL", settings.database_url),
        "auth": {
            "algorithm": settings.jwt_algorithm,
            "token_expiry_minutes": settings.access_token_expire_minutes,
            "secret_prefix": settings.jwt_secret[:8],
        },
    }


@router.get("/health/ready")
async def readiness_check() -> dict:
    """Readiness check - verifies database connectivity."""
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        return {"status": "ready", "database": "connected"}
    except Exception as e:
        return {"status": "not_ready", "database": str(e)}
