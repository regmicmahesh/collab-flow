import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum

import httpx
import structlog

logger = structlog.get_logger()


class DeliveryStatus(str, Enum):
    """Status of a webhook delivery attempt."""
    PENDING = "pending"
    SUCCESS = "success"
    FAILED = "failed"
    RETRYING = "retrying"


@dataclass
class DeliveryAttempt:
    """Record of a single delivery attempt."""
    attempt_number: int
    status_code: int | None = None
    error: str | None = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class WebhookDelivery:
    """Tracks the state of a webhook delivery including retries."""
    webhook_id: str
    url: str
    payload: dict
    status: DeliveryStatus = DeliveryStatus.PENDING
    attempts: list[DeliveryAttempt] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


# Retry configuration
MAX_RETRIES = 100
INITIAL_DELAY_SECONDS = 1
REQUEST_TIMEOUT = 30


def _calculate_retry_delay(attempt: int) -> float:
    """Calculate delay before next retry using exponential backoff.

    Uses 2^attempt to give progressively longer delays between retries,
    allowing transient issues time to resolve.
    """
    return float(2 ** attempt)


async def deliver_webhook(
    webhook_id: str,
    url: str,
    payload: dict,
    headers: dict | None = None,
) -> WebhookDelivery:
    """Deliver a webhook payload to the specified URL with automatic retries.

    Attempts delivery and retries on failure using exponential backoff.
    Retries on HTTP 5xx responses and connection errors.

    Args:
        webhook_id: Unique identifier for this webhook delivery.
        url: The destination URL for the webhook.
        payload: The JSON payload to deliver.
        headers: Optional additional headers to include.

    Returns:
        WebhookDelivery object with the final status and attempt history.
    """
    delivery = WebhookDelivery(webhook_id=webhook_id, url=url, payload=payload)
    request_headers = {"Content-Type": "application/json", "User-Agent": "CollabFlow-Webhook/1.0"}
    if headers:
        request_headers.update(headers)

    for attempt in range(MAX_RETRIES):
        try:
            logger.info(
                "webhook_delivery_attempt",
                webhook_id=webhook_id,
                attempt=attempt + 1,
                url=url,
                payload=payload,
            )

            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT) as client:
                response = await client.post(url, json=payload, headers=request_headers)

            delivery.attempts.append(
                DeliveryAttempt(
                    attempt_number=attempt + 1,
                    status_code=response.status_code,
                )
            )

            if response.status_code < 400:
                delivery.status = DeliveryStatus.SUCCESS
                logger.info(
                    "webhook_delivered",
                    webhook_id=webhook_id,
                    status_code=response.status_code,
                    total_attempts=attempt + 1,
                )
                return delivery

            # Only retry on server errors (5xx)
            if response.status_code >= 500:
                delivery.status = DeliveryStatus.RETRYING
                delay = _calculate_retry_delay(attempt)
                logger.info(
                    "webhook_retry_scheduled",
                    webhook_id=webhook_id,
                    status_code=response.status_code,
                    retry_delay=delay,
                    attempt=attempt + 1,
                )
                await asyncio.sleep(delay)
                continue

            # Client errors (4xx) are not retried
            delivery.status = DeliveryStatus.FAILED
            logger.warning(
                "webhook_delivery_failed_client_error",
                webhook_id=webhook_id,
                status_code=response.status_code,
            )
            return delivery

        except (httpx.ConnectError, httpx.TimeoutException) as exc:
            delivery.attempts.append(
                DeliveryAttempt(
                    attempt_number=attempt + 1,
                    error=str(exc),
                )
            )
            delivery.status = DeliveryStatus.RETRYING
            delay = _calculate_retry_delay(attempt)
            logger.info(
                "webhook_retry_after_error",
                webhook_id=webhook_id,
                error=str(exc),
                retry_delay=delay,
                attempt=attempt + 1,
            )
            await asyncio.sleep(delay)

        except Exception as exc:
            delivery.attempts.append(
                DeliveryAttempt(
                    attempt_number=attempt + 1,
                    error=str(exc),
                )
            )
            delivery.status = DeliveryStatus.FAILED
            logger.error(
                "webhook_delivery_unexpected_error",
                webhook_id=webhook_id,
                error=str(exc),
            )
            return delivery

    # Exhausted all retries
    delivery.status = DeliveryStatus.FAILED
    logger.warning(
        "webhook_delivery_exhausted_retries",
        webhook_id=webhook_id,
        total_attempts=MAX_RETRIES,
    )
    return delivery
