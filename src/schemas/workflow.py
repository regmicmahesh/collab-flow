from pydantic import BaseModel, Field
from datetime import datetime


class WorkflowStepCreate(BaseModel):
    """Schema for creating a workflow step."""
    name: str = Field(min_length=1, max_length=200)
    step_type: str
    config: dict = Field(default_factory=dict)
    order: int


class WorkflowCreate(BaseModel):
    """Schema for creating a workflow."""
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    config: dict = Field(default_factory=dict)
    steps: list[WorkflowStepCreate] = Field(default_factory=list)


class WorkflowResponse(BaseModel):
    """Schema for workflow API responses."""
    id: int
    name: str
    description: str
    status: str
    version: int
    owner_id: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class WorkflowUpdate(BaseModel):
    """Schema for updating a workflow."""
    name: str | None = None
    description: str | None = None
    config: dict | None = None
    status: str | None = None


class DiffChange(BaseModel):
    """A single change entry in a diff."""
    path: str | None = None
    field: str | None = None
    type: str | None = None
    old_value: object = None
    new_value: object = None
    value: object = None


class StepChange(BaseModel):
    """A step-level change in a diff."""
    type: str
    order: int
    step: dict | None = None
    changes: list[DiffChange] | None = None


class WorkflowDiffResponse(BaseModel):
    """Structured diff between two workflow versions."""
    old_version: int
    new_version: int
    metadata_changes: list[DiffChange]
    config_changes: list[DiffChange]
    step_changes: list[StepChange]
