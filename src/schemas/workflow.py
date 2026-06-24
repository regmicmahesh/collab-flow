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


class WorkflowSearchResponse(BaseModel):
    """Schema for workflow search result entries."""
    id: int
    name: str
    description: str
    status: str
    version: int
    owner_id: int
    config: dict
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SearchResultsResponse(BaseModel):
    """Paginated search results."""
    results: list[WorkflowSearchResponse]
    total: int
    query: str
