from pydantic import BaseModel, Field
from datetime import datetime


class TemplatePublish(BaseModel):
    """Schema for publishing a workflow as a template."""
    workflow_id: int
    name: str = Field(min_length=1, max_length=200)
    description: str = ""
    category: str = Field(default="general", max_length=50)


class TemplateResponse(BaseModel):
    """Schema for template API responses."""
    id: int
    name: str
    description: str
    category: str
    author_id: int
    config: dict
    steps_config: list
    is_published: bool
    use_count: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TemplateListResponse(BaseModel):
    """Schema for listing templates (public view)."""
    id: int
    name: str
    description: str
    category: str
    author_id: int
    config: dict
    steps_config: list
    use_count: int
    created_at: datetime

    model_config = {"from_attributes": True}


class TemplateUseRequest(BaseModel):
    """Schema for creating a workflow from a template."""
    name: str = Field(min_length=1, max_length=200, description="Name for the new workflow")
    description: str = ""
