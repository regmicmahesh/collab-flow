"""Pydantic schemas for webhook configuration and ingestion."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class WebhookConfigCreate(BaseModel):
    """Schema for registering a new webhook configuration."""

    label: str = Field(min_length=1, max_length=100, description="Human-readable label for this webhook source.")


class WebhookConfigResponse(BaseModel):
    """Schema returned after creating or retrieving a webhook config.

    The ``signing_secret`` is only included on creation so the caller
    can store it; subsequent GET requests redact it.
    """

    id: int
    workflow_id: int
    label: str
    signing_secret: str | None = Field(
        default=None,
        description="Signing secret — only returned at creation time.",
    )
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class WebhookConfigListItem(BaseModel):
    """Abbreviated view used when listing webhook configs (secret redacted)."""

    id: int
    workflow_id: int
    label: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class WebhookDeliveryResponse(BaseModel):
    """Response returned after a verified webhook delivery."""

    accepted: bool
    execution_id: int | None = None
    message: str = "Webhook received"
