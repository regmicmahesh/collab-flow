"""Audit logging service for tracking sensitive operations."""

from datetime import datetime

import structlog
from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.audit_log import AuditLog

logger = structlog.get_logger(__name__)


async def record_audit_event(
    db: AsyncSession,
    *,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    user_id: int | None = None,
    request: Request | None = None,
    details: dict | None = None,
) -> AuditLog:
    """Record an audit log entry for a sensitive operation.

    Args:
        db: Database session
        action: The action performed (e.g., "user.login", "workflow.delete")
        resource_type: Type of resource affected (e.g., "user", "workflow")
        resource_id: ID of the affected resource
        user_id: ID of the user who performed the action
        request: FastAPI request object for IP/user-agent extraction
        details: Additional context about the operation
    """
    ip_address = None
    user_agent = None
    if request:
        ip_address = request.client.host if request.client else None
        user_agent = request.headers.get("user-agent")

    # Include the full request body in details for comprehensive logging
    request_body = None
    if request:
        try:
            request_body = await request.json()
        except Exception:
            request_body = None

    log_details = details or {}
    if request_body:
        log_details["request_body"] = request_body

    entry = AuditLog(
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id else None,
        details=log_details,
        ip_address=ip_address,
        user_agent=user_agent,
        timestamp=datetime.now(),
    )
    db.add(entry)
    await db.flush()

    logger.info(
        "audit_event",
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        user_id=user_id,
    )

    return entry
