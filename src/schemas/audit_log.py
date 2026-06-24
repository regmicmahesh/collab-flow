from pydantic import BaseModel
from datetime import datetime


class AuditLogResponse(BaseModel):
    """Schema for audit log API responses."""
    id: int
    user_id: int | None
    action: str
    resource_type: str
    resource_id: str | None
    details: dict
    ip_address: str | None
    user_agent: str | None
    timestamp: datetime

    model_config = {"from_attributes": True}


class AuditLogQuery(BaseModel):
    """Schema for filtering audit logs."""
    action: str | None = None
    resource_type: str | None = None
    user_id: int | None = None
