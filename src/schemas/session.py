from pydantic import BaseModel
from datetime import datetime


class SessionResponse(BaseModel):
    """Schema for session API responses."""
    id: int
    ip_address: str
    user_agent: str
    is_active: bool
    last_activity: datetime
    created_at: datetime
    expires_at: datetime

    model_config = {"from_attributes": True}


class SessionRevokeResponse(BaseModel):
    """Schema for session revocation responses."""
    revoked_count: int
    message: str
