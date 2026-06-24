from pydantic import BaseModel, Field
from datetime import datetime


class WorkflowStepImport(BaseModel):
    """Schema for a step within an imported workflow."""
    name: str = Field(min_length=1, max_length=200)
    step_type: str
    config: dict = Field(default_factory=dict)
    order: int


class WorkflowImport(BaseModel):
    """Schema for importing a workflow from JSON.

    Accepts a complete workflow definition including metadata
    and steps for recreation in the current environment.
    """
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    owner_id: int | None = None
    status: str = "draft"
    config: dict = Field(default_factory=dict)
    steps: list[WorkflowStepImport] = Field(default_factory=list)


class WorkflowImportResponse(BaseModel):
    """Schema for workflow import response."""
    id: int
    name: str
    description: str
    status: str
    owner_id: int
    steps_imported: int
    created_at: datetime

    model_config = {"from_attributes": True}
