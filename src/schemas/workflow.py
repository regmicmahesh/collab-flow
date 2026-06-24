from enum import Enum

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


class WorkflowVersionResponse(BaseModel):
    """Schema for workflow version history entries."""
    id: int
    workflow_id: int
    version_number: int
    name: str
    description: str
    status: str
    config: dict
    changed_by: int
    created_at: datetime

    model_config = {"from_attributes": True}


class WorkflowUpdate(BaseModel):
    """Schema for updating a workflow."""
    name: str | None = None
    description: str | None = None
    config: dict | None = None
    status: str | None = None


class PermissionRole(str, Enum):
    """Valid permission roles for workflow access."""
    viewer = "viewer"
    editor = "editor"
    admin = "admin"


class PermissionGrant(BaseModel):
    """Schema for granting a permission on a workflow."""
    user_id: int
    role: PermissionRole


class PermissionResponse(BaseModel):
    """Schema for workflow permission API responses."""
    id: int
    workflow_id: int
    user_id: int
    role: str
    granted_by: int
    created_at: datetime

    model_config = {"from_attributes": True}
