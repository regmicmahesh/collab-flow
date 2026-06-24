"""Pydantic schemas for execution log entries."""

from datetime import datetime

from pydantic import BaseModel


class ExecutionLogResponse(BaseModel):
    """Schema for execution log API responses."""

    id: int
    execution_id: int
    step_name: str
    step_order: int
    level: str
    message: str
    step_config: dict
    output: dict
    duration_ms: int | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ExecutionLogSummary(BaseModel):
    """Compact summary for log listing."""

    id: int
    step_name: str
    step_order: int
    level: str
    message: str
    duration_ms: int | None
    created_at: datetime

    model_config = {"from_attributes": True}