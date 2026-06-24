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


class PasswordResetRequest(BaseModel):
    """Schema for requesting a password reset token."""
    email: EmailStr


class PasswordResetConfirm(BaseModel):
    """Schema for confirming a password reset with the token."""
    token: str
    new_password: str = Field(min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    """Schema for changing password while authenticated."""
    new_password: str = Field(min_length=8, max_length=128)
