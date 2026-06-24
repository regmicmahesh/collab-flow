from pydantic import BaseModel, EmailStr
from datetime import datetime


class UserCreate(BaseModel):
    """Schema for creating a new user."""
    email: EmailStr
    password: str
    name: str


class UserResponse(BaseModel):
    """Schema for user API responses."""
    id: int
    email: str
    name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    """Schema for updating user profile."""
    name: str | None = None
    email: EmailStr | None = None


class InvitationCreate(BaseModel):
    """Schema for creating a user invitation."""
    email: EmailStr
    role: str = "member"


class InvitationResponse(BaseModel):
    """Schema for invitation API responses."""
    id: int
    email: str
    invited_by: int
    inviter_email: str
    role: str
    created_at: datetime
    expires_at: datetime

    model_config = {"from_attributes": True}


class InvitationAccept(BaseModel):
    """Schema for accepting an invitation and creating an account."""
    token: str
    name: str
    password: str
