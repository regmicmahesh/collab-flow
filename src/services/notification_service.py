"""Service for sending workflow event notifications via webhook and email."""
import httpx
import structlog
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from src.models.notification import NotificationConfig

logger = structlog.get_logger()

# Default notification templates for different event types
DEFAULT_TEMPLATES = {
    "completed": "Workflow '{workflow_name}' completed successfully at {timestamp}. Duration: {duration}s",
    "failed": "Workflow '{workflow_name}' failed at {timestamp}. Error: {error_message}",
    "started": "Workflow '{workflow_name}' execution started at {timestamp}",
    "cancelled": "Workflow '{workflow_name}' was cancelled by {user_name} at {timestamp}",
}


def render_notification_template(template: str, context: dict) -> str:
    """Render a notification template with the provided context variables.

    Uses Python's str.format() for template rendering, which supports
    named placeholders like {workflow_name}, {event}, {details}, etc.

    Args:
        template: Template string with {placeholder} variables.
        context: Dictionary of values to substitute into the template.

    Returns:
        The rendered notification message string.
    """
    try:
        return template.format(**context)
    except KeyError as e:
        logger.warning("template_render_missing_key", key=str(e), template=template)
        # Fall back to partial rendering - replace what we can
        for key, value in context.items():
            template = template.replace(f"{{{key}}}", str(value))
        return template


async def send_webhook_notification(
    url: str,
    payload: dict,
    headers: dict | None = None,
) -> bool:
    """Send a notification payload to a webhook URL.

    Performs an HTTP POST to the specified URL with the notification
    payload as JSON. Includes timeout and error handling for reliability.

    Args:
        url: The webhook endpoint URL.
        payload: JSON-serializable notification data.
        headers: Optional custom headers to include in the request.

    Returns:
        True if the webhook was delivered successfully, False otherwise.
    """
    request_headers = {"Content-Type": "application/json", "User-Agent": "CollabFlow/0.5.0"}
    if headers:
        request_headers.update(headers)

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(url, json=payload, headers=request_headers)

        if response.status_code < 400:
            await logger.ainfo("webhook_delivered", url=url, status=response.status_code)
            return True
        else:
            await logger.awarning(
                "webhook_delivery_failed",
                url=url,
                status=response.status_code,
                body=response.text[:200],
            )
            return False
    except httpx.TimeoutException:
        await logger.awarning("webhook_timeout", url=url)
        return False
    except Exception as e:
        await logger.aerror("webhook_error", url=url, error=str(e))
        return False


async def dispatch_notification(
    db: AsyncSession,
    workflow_id: int,
    event: str,
    context: dict,
) -> int:
    """Dispatch notifications for a workflow event.

    Finds all active notification configs for the workflow that are
    subscribed to the given event type, renders their templates, and
    sends them via the appropriate channel.

    Args:
        db: Database session.
        workflow_id: The workflow that triggered the event.
        event: Event type (e.g. "completed", "failed", "started").
        context: Template context variables.

    Returns:
        Number of notifications successfully sent.
    """
    result = await db.execute(
        select(NotificationConfig).where(
            NotificationConfig.workflow_id == workflow_id,
            NotificationConfig.is_active == True,  # noqa: E712
        )
    )
    configs = list(result.scalars().all())

    sent_count = 0
    for config in configs:
        # Check if this config is subscribed to this event type
        if config.events and event not in config.events:
            continue

        # Render the notification message from the template
        message = render_notification_template(config.template, context)

        if config.channel == "webhook":
            payload = {
                "event": event,
                "workflow_id": workflow_id,
                "message": message,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "context": context,
            }
            success = await send_webhook_notification(
                config.destination, payload, config.headers
            )
        elif config.channel == "email":
            # Email sending would integrate with an SMTP service
            # For now, just log the email that would be sent
            await logger.ainfo(
                "email_notification",
                to=config.destination,
                message=message,
                event=event,
            )
            success = True
        else:
            await logger.awarning("unknown_notification_channel", channel=config.channel)
            continue

        if success:
            sent_count += 1
            await db.execute(
                update(NotificationConfig)
                .where(NotificationConfig.id == config.id)
                .values(
                    last_sent_at=datetime.now(timezone.utc),
                    failure_count=0,
                )
            )
        else:
            await db.execute(
                update(NotificationConfig)
                .where(NotificationConfig.id == config.id)
                .values(failure_count=config.failure_count + 1)
            )

    await logger.ainfo(
        "notifications_dispatched",
        workflow_id=workflow_id,
        event=event,
        total=len(configs),
        sent=sent_count,
    )
    return sent_count
