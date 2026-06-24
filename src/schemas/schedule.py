from pydantic import BaseModel, Field
from datetime import datetime


class ScheduleCreate(BaseModel):
    """Schema for creating a workflow schedule."""
    cron_expression: str = Field(
        min_length=9,
        max_length=100,
        description="Cron expression (e.g. '*/5 * * * *' for every 5 minutes)",
        examples=["*/5 * * * *", "0 9 * * 1-5", "0 0 1 * *"],
    )
    description: str = Field(default="", max_length=500)
    timezone: str = Field(default="UTC", max_length=50)
    is_active: bool = True


class ScheduleUpdate(BaseModel):
    """Schema for updating a workflow schedule."""
    cron_expression: str | None = Field(default=None, min_length=9, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    timezone: str | None = Field(default=None, max_length=50)
    is_active: bool | None = None


class ScheduleResponse(BaseModel):
    """Schema for schedule API responses."""
    id: int
    workflow_id: int
    created_by: int
    cron_expression: str
    description: str
    is_active: bool
    timezone: str
    last_run_at: datetime | None
    next_run_at: datetime | None
    run_count: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
