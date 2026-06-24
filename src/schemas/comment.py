from pydantic import BaseModel, Field
from datetime import datetime


class CommentCreate(BaseModel):
    """Schema for creating a workflow comment."""
    body: str = Field(min_length=1)
    parent_id: int | None = None


class CommentUpdate(BaseModel):
    """Schema for updating a comment."""
    body: str = Field(min_length=1)


class CommentResponse(BaseModel):
    """Schema for comment API responses."""
    id: int
    workflow_id: int
    author_id: int
    body: str
    parent_id: int | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
