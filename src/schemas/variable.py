"""Pydantic schemas for workflow variables."""

from datetime import datetime

from pydantic import BaseModel, Field


class VariableCreate(BaseModel):
    """Schema for creating a workflow variable."""

    name: str = Field(min_length=1, max_length=255)
    value: str
    is_secret: bool = False
    description: str = ""


class VariableUpdate(BaseModel):
    """Schema for updating a workflow variable."""

    value: str | None = None
    description: str | None = None


class VariableResponse(BaseModel):
    """Schema for variable API responses."""

    id: int
    workflow_id: int
    name: str
    value: str
    is_secret: bool
    description: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}