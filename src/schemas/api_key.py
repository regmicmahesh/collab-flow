from pydantic import BaseModel, Field
from datetime import datetime


class ApiKeyCreate(BaseModel):
    """Schema for creating a new API key."""
    name: str = Field(min_length=1, max_length=100, description="Friendly name for the key")
    expires_at: datetime | None = Field(default=None, description="Optional expiry timestamp")


class ApiKeyResponse(BaseModel):
    """Schema for API key responses."""
    id: int
    name: str
    key: str
    is_active: bool
    last_used_at: datetime | None
    expires_at: datetime | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ApiKeyCreatedResponse(BaseModel):
    """Response returned when a new API key is created (includes full key)."""
    id: int
    name: str
    key: str
    is_active: bool
    expires_at: datetime | None
    created_at: datetime
    message: str = "Store this key securely — it will not be shown again."

    model_config = {"from_attributes": True}
