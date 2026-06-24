"""Webhook management and ingestion endpoints.

Management endpoints (creating / listing / revoking configs) require JWT
authentication.  The ingestion endpoint (``POST /receive/{webhook_config_id}``)
is unauthenticated but validated via HMAC-SHA256 signature.
"""

from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.security import get_current_user_id
from src.database import get_db
from src.models.execution import WorkflowExecution
from src.models.workflow import Workflow, WebhookConfig
from src.schemas.webhook import (
    WebhookConfigCreate,
    WebhookConfigListItem,
    WebhookConfigResponse,
    WebhookDeliveryResponse,
)
from src.utils.webhook_signatures import generate_signing_secret, verify_signature

logger = structlog.get_logger()

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


# ---------------------------------------------------------------------------
# Management endpoints (JWT-authenticated)
# ---------------------------------------------------------------------------


@router.post(
    "/workflows/{workflow_id}/configs",
    response_model=WebhookConfigResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_webhook_config(
    workflow_id: int,
    data: WebhookConfigCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> WebhookConfigResponse:
    """Register a new webhook config for a workflow.

    Returns the signing secret **once** — the caller must store it securely.
    """
    # Verify the workflow exists and belongs to the authenticated user.
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    workflow = result.scalar_one_or_none()
    if not workflow:
        raise HTTPException(status_code=404, detail="Workflow not found")

    signing_secret = generate_signing_secret()

    config = WebhookConfig(
        workflow_id=workflow_id,
        label=data.label,
        signing_secret=signing_secret,
    )
    db.add(config)
    await db.flush()

    logger.info(
        "webhook_config_created",
        webhook_config_id=config.id,
        workflow_id=workflow_id,
        user_id=user_id,
    )

    return WebhookConfigResponse(
        id=config.id,
        workflow_id=config.workflow_id,
        label=config.label,
        signing_secret=signing_secret,
        is_active=config.is_active,
        created_at=config.created_at,
        updated_at=config.updated_at,
    )


@router.get(
    "/workflows/{workflow_id}/configs",
    response_model=list[WebhookConfigListItem],
)
async def list_webhook_configs(
    workflow_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[WebhookConfig]:
    """List all webhook configs for a workflow (secrets redacted)."""
    result = await db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.owner_id == user_id)
    )
    if not result.scalar_one_or_none():
        raise HTTPException(status_code=404, detail="Workflow not found")

    configs = await db.execute(
        select(WebhookConfig)
        .where(WebhookConfig.workflow_id == workflow_id)
        .order_by(WebhookConfig.created_at.desc())
    )
    return list(configs.scalars().all())


@router.delete(
    "/configs/{config_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def revoke_webhook_config(
    config_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    """Deactivate a webhook config (soft-revoke)."""
    result = await db.execute(
        select(WebhookConfig)
        .join(Workflow, Workflow.id == WebhookConfig.workflow_id)
        .where(WebhookConfig.id == config_id, Workflow.owner_id == user_id)
    )
    config = result.scalar_one_or_none()
    if not config:
        raise HTTPException(status_code=404, detail="Webhook config not found")

    config.is_active = False
    await db.flush()
    logger.info("webhook_config_revoked", webhook_config_id=config_id, user_id=user_id)


# ---------------------------------------------------------------------------
# Ingestion endpoint (signature-authenticated, no JWT)
# ---------------------------------------------------------------------------


@router.post(
    "/receive/{webhook_config_id}",
    response_model=WebhookDeliveryResponse,
)
async def receive_webhook(
    webhook_config_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    x_collabflow_signature: str = Header(..., description="HMAC-SHA256 signature of the request body"),
) -> WebhookDeliveryResponse:
    """Receive and verify an incoming webhook delivery.

    The caller must include an ``X-CollabFlow-Signature`` header containing
    the HMAC-SHA256 signature (``sha256=<hex>``) computed with the signing
    secret issued at config creation time.
    """
    body = await request.body()

    # Look up the webhook config.
    result = await db.execute(
        select(WebhookConfig).where(WebhookConfig.id == webhook_config_id)
    )
    config = result.scalar_one_or_none()

    if not config or not config.is_active:
        logger.warning("webhook_config_not_found", webhook_config_id=webhook_config_id)
        raise HTTPException(status_code=404, detail="Webhook config not found")

    # Verify the HMAC signature (timing-safe).
    if not verify_signature(body, config.signing_secret, x_collabflow_signature):
        logger.warning(
            "webhook_signature_invalid",
            webhook_config_id=webhook_config_id,
            workflow_id=config.workflow_id,
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid webhook signature",
        )

    # Enqueue an execution for the associated workflow.
    execution = WorkflowExecution(
        workflow_id=config.workflow_id,
        triggered_by=config.workflow_id,  # attribute to the webhook itself
        status="pending",
        result={"source": "webhook", "webhook_config_id": config.id},
    )
    db.add(execution)
    await db.flush()

    logger.info(
        "webhook_delivery_accepted",
        webhook_config_id=webhook_config_id,
        workflow_id=config.workflow_id,
        execution_id=execution.id,
    )

    return WebhookDeliveryResponse(
        accepted=True,
        execution_id=execution.id,
        message="Webhook verified and execution enqueued",
    )
