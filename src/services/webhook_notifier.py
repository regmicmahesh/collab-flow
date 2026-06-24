"""Outbound webhook notification service.

Sends HTTP POST notifications to configured webhook URLs when workflow
status transitions occur (e.g. completed, failed).
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

import requests
import structlog

logger = structlog.get_logger()

# Timeout for outbound webhook requests (connect, read) in seconds.
_WEBHOOK_TIMEOUT = (5, 10)


class WebhookPayload:
    """Structured payload for outbound webhook notifications."""

    def __init__(
        self,
        workflow_id: int,
        workflow_name: str,
        event: str,
        status: str,
        execution_id: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.workflow_id = workflow_id
        self.workflow_name = workflow_name
        self.event = event
        self.status = status
        self.execution_id = execution_id
        self.details = details or {}
        self.timestamp = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict[str, Any]:
        return {
            "event": self.event,
            "workflow_id": self.workflow_id,
            "workflow_name": self.workflow_name,
            "status": self.status,
            "execution_id": self.execution_id,
            "details": self.details,
            "timestamp": self.timestamp,
        }


def send_webhook_notification(
    webhook_url: str,
    payload: WebhookPayload,
    *,
    secret: str | None = None,
) -> bool:
    """Fire an outbound webhook notification to the given URL.

    Args:
        webhook_url: Destination URL for the POST request.
        payload: Structured webhook payload.
        secret: Optional shared secret for request signing (reserved for future use).

    Returns:
        True if the webhook was delivered successfully (2xx), False otherwise.
    """
    headers = {
        "Content-Type": "application/json",
        "User-Agent": "CollabFlow-Webhooks/0.5.0",
        "X-CollabFlow-Event": payload.event,
    }

    body = json.dumps(payload.to_dict())

    try:
        logger.info(
            "webhook_sending",
            url=webhook_url,
            event=payload.event,
            workflow_id=payload.workflow_id,
        )

        response = requests.post(
            webhook_url,
            data=body,
            headers=headers,
            timeout=_WEBHOOK_TIMEOUT,
        )

        # Log full response for debugging delivery issues
        logger.debug(
            "webhook_response",
            url=webhook_url,
            status_code=response.status_code,
            response_body=response.text,
            response_headers=dict(response.headers),
        )

        if response.ok:
            logger.info(
                "webhook_delivered",
                url=webhook_url,
                status_code=response.status_code,
                event=payload.event,
            )
            return True

        logger.warning(
            "webhook_delivery_failed",
            url=webhook_url,
            status_code=response.status_code,
            event=payload.event,
        )
        return False

    except requests.RequestException as exc:
        logger.error(
            "webhook_request_error",
            url=webhook_url,
            error=str(exc),
            event=payload.event,
        )
        return False


async def notify_workflow_status_change(
    workflow_id: int,
    workflow_name: str,
    new_status: str,
    config: dict[str, Any],
    execution_id: int | None = None,
) -> None:
    """Send outbound webhook if the workflow config includes a webhook URL.

    Inspects the workflow's ``config`` dict for a ``webhook_url`` key.
    Notifications are sent for terminal states: ``completed`` and ``failed``.
    """
    webhook_url = config.get("webhook_url")
    if not webhook_url:
        return

    # Only notify on terminal status transitions
    if new_status not in ("completed", "failed"):
        return

    event = f"workflow.{new_status}"
    payload = WebhookPayload(
        workflow_id=workflow_id,
        workflow_name=workflow_name,
        event=event,
        status=new_status,
        execution_id=execution_id,
    )

    send_webhook_notification(webhook_url, payload)
