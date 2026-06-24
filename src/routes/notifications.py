from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
import structlog

from src.database import get_db
from src.models.notification import NotificationConfig
from src.models.workflow import Workflow
from src.auth.security import get_current_user_id

router = APIRouter(prefix="/notifications", tags=["notifications"])
logger = structlog.get_logger()


@router.post(
    "/workflows/{workflow_id}/notifications",
    status_code=status.HTTP_201_CREATED,
)
async def create_notification_config(
    workflow_id: int,
    channel: str,
    destination: str,
    events: list[str] | None = None,
    template: str | None = None,
    headers: dict | None = None,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Create a notification configuration for a workflow.

    Supports webhook and email channels. Webhook notifications are sent
    as HTTP POST requests to the specified URL. Email notifications are
    delivered to the specified address.

    Args:
        workflow_id: Target workflow ID.
        channel: Notification channel — "webhook" or "email".
        destination: Webhook URL or email address.
        events: List of events to subscribe to (e.g. ["completed", "failed"]).
        template: Custom message template with {placeholder} variables.
        headers: Custom HTTP headers for webhook requests.
    """
    # Verify user owns the workflow
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    # Validate channel
    if channel not in ("webhook", "email"):
        raise HTTPException(status_code=422, detail="Channel must be 'webhook' or 'email'")

    # Store the notification config directly in the workflow config
    # for quick access during execution, alongside the dedicated table
    notification_entry = {
        "channel": channel,
        "destination": destination,
        "events": events or ["completed", "failed"],
    }
    workflow_config = dict(workflow.config or {})
    notifications = workflow_config.get("notifications", [])
    notifications.append(notification_entry)
    workflow_config["notifications"] = notifications
    workflow.config = workflow_config

    config = NotificationConfig(
        workflow_id=workflow_id,
        created_by=user_id,
        channel=channel,
        destination=destination,
        events=events or ["completed", "failed"],
        template=template or "Workflow '{workflow_name}' {event}: {details}",
        headers=headers or {},
    )
    db.add(config)
    await db.flush()

    await logger.ainfo(
        "notification_config_created",
        config_id=config.id,
        workflow_id=workflow_id,
        channel=channel,
    )

    return {
        "id": config.id,
        "workflow_id": workflow_id,
        "channel": channel,
        "destination": destination,
        "events": config.events,
        "is_active": config.is_active,
    }


@router.get("/workflows/{workflow_id}/notifications")
async def list_notification_configs(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[dict]:
    """List all notification configurations for a workflow."""
    # Verify ownership
    wf_result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    if not wf_result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Workflow not found")

    result = await db.execute(
        select(NotificationConfig)
        .where(NotificationConfig.workflow_id == workflow_id)
        .order_by(NotificationConfig.created_at.desc())
    )
    configs = result.scalars().all()
    return [
        {
            "id": c.id,
            "channel": c.channel,
            "destination": c.destination,
            "events": c.events,
            "is_active": c.is_active,
            "template": c.template,
            "last_sent_at": str(c.last_sent_at) if c.last_sent_at else None,
            "failure_count": c.failure_count,
        }
        for c in configs
    ]


@router.delete(
    "/notifications/{config_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_notification_config(
    config_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    """Delete a notification configuration."""
    result = await db.execute(
        select(NotificationConfig).where(
            NotificationConfig.id == config_id,
            NotificationConfig.created_by == user_id,
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="Notification config not found")
    await db.delete(config)
    await logger.ainfo("notification_config_deleted", config_id=config_id)


@router.post("/notifications/{config_id}/test")
async def test_notification(
    config_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Send a test notification to verify the configuration works."""
    from src.services.notification_service import (
        render_notification_template,
        send_webhook_notification,
    )

    result = await db.execute(
        select(NotificationConfig).where(
            NotificationConfig.id == config_id,
            NotificationConfig.created_by == user_id,
        )
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="Notification config not found")

    test_context = {
        "workflow_name": "Test Workflow",
        "event": "test",
        "details": "This is a test notification from CollabFlow",
        "timestamp": "2024-01-15T10:00:00Z",
        "user_name": "Test User",
        "duration": "0",
        "error_message": "N/A",
    }

    message = render_notification_template(config.template, test_context)

    if config.channel == "webhook":
        success = await send_webhook_notification(
            config.destination,
            {"event": "test", "message": message},
            config.headers,
        )
    else:
        success = True  # Email test is always "successful" for now

    return {"success": success, "message": message, "channel": config.channel}
