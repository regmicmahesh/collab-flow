from pydantic import BaseModel, Field, field_validator
from datetime import datetime

from src.utils.sanitize import sanitize_name, sanitize_description


class WorkflowStepCreate(BaseModel):
    """Schema for creating a workflow step."""
    name: str = Field(min_length=1, max_length=200)
    step_type: str
    config: dict = Field(default_factory=dict)
    order: int

    @field_validator("name")
    @classmethod
    def sanitize_step_name(cls, v: str) -> str:
        v = sanitize_name(v)
        if not v:
            raise ValueError("Step name must not be empty after sanitization")
        return v


class WorkflowCreate(BaseModel):
    """Schema for creating a workflow."""
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    config: dict = Field(default_factory=dict)
    steps: list[WorkflowStepCreate] = Field(default_factory=list)

    @field_validator("name")
    @classmethod
    def sanitize_workflow_name(cls, v: str) -> str:
        v = sanitize_name(v)
        if not v:
            raise ValueError("Workflow name must not be empty after sanitization")
        return v

    @field_validator("description")
    @classmethod
    def sanitize_workflow_description(cls, v: str) -> str:
        return sanitize_description(v)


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

    @field_validator("name")
    @classmethod
    def sanitize_workflow_name(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = sanitize_name(v)
        if not v:
            raise ValueError("Workflow name must not be empty after sanitization")
        return v

    @field_validator("description")
    @classmethod
    def sanitize_workflow_description(cls, v: str | None) -> str | None:
        if v is None:
            return v
        return sanitize_description(v)
