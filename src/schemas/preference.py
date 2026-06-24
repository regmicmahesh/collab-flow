"""Pydantic schemas for user preferences."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class PreferenceCreate(BaseModel):
    """Schema for creating or updating a user preference."""

    key: str = Field(min_length=1, max_length=100, description="Preference key.")
    value: Any = Field(description="Preference value (any valid JSON).")


class PreferenceResponse(BaseModel):
    """Schema for a single preference entry."""

    id: int
    user_id: int
    key: str
    value: Any
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PreferenceBulkUpdate(BaseModel):
    """Schema for setting multiple preferences at once."""

    preferences: list[PreferenceCreate] = Field(
        min_length=1,
        max_length=50,
        description="List of preferences to upsert.",
    )
