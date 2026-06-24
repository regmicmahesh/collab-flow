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


class WorkflowDependencyCreate(BaseModel):
    """Schema for creating a dependency between two workflows."""
    workflow_id: int = Field(description="The workflow that has the dependency.")
    depends_on_id: int = Field(description="The workflow that must complete first.")


class WorkflowDependencyResponse(BaseModel):
    """Schema for workflow dependency API responses."""
    id: int
    workflow_id: int
    depends_on_id: int
    created_by: int
    created_at: datetime

    model_config = {"from_attributes": True}
