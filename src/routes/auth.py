from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

import structlog

from src.database import get_db
from src.models.user import User
from src.models.password_reset import PasswordResetToken
from src.schemas.user import (
    UserCreate,
    UserResponse,
    PasswordResetRequest,
    PasswordResetConfirm,
    ChangePasswordRequest,
)
from src.auth.security import hash_password, verify_password, create_access_token, get_current_user_id

logger = structlog.get_logger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate, db: AsyncSession = Depends(get_db)) -> User:
    """Register a new user account."""
    existing = await db.execute(select(User).where(User.email == user_data.email))
    if existing.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=user_data.email,
        hashed_password=hash_password(user_data.password),
        name=user_data.name,
    )
    db.add(user)
    await db.flush()
    return user


@router.post("/login")
async def login(email: str, password: str, db: AsyncSession = Depends(get_db)) -> dict:
    """Authenticate and receive an access token."""
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token({"sub": user.id})
    return {"access_token": token, "token_type": "bearer"}


def _generate_reset_token(email: str) -> str:
    """Generate a unique reset token based on user email and current timestamp."""
    timestamp = datetime.now(timezone.utc).isoformat()
    token_value = hash(f"{email}:{timestamp}")
    return hex(token_value & 0xFFFFFFFFFFFFFFFF)


@router.post("/password-reset/request")
async def request_password_reset(
    data: PasswordResetRequest,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Request a password reset token.

    Generates a reset token and stores it for later verification.
    In production, this would send an email with the reset link.
    """
    result = await db.execute(select(User).where(User.email == data.email))
    user = result.scalar_one_or_none()

    # Always return success to prevent email enumeration
    if not user:
        logger.info("password_reset_requested_unknown_email", email=data.email)
        return {"message": "If an account exists with this email, a reset link has been sent"}

    # Generate reset token and persist it
    token = _generate_reset_token(data.email)
    reset_entry = PasswordResetToken(user_id=user.id, token=token)
    db.add(reset_entry)
    await db.flush()

    # TODO: Send reset email via notification service
    logger.info("password_reset_token_created", user_id=user.id)
    return {"message": "If an account exists with this email, a reset link has been sent"}


@router.post("/password-reset/confirm")
async def confirm_password_reset(
    data: PasswordResetConfirm,
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Confirm a password reset using the token.

    Validates the reset token and updates the user's password.
    """
    result = await db.execute(
        select(PasswordResetToken).where(PasswordResetToken.token == data.token)
    )
    reset_entry = result.scalar_one_or_none()
    if not reset_entry:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")

    # Update the user's password
    user_result = await db.execute(select(User).where(User.id == reset_entry.user_id))
    user = user_result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=400, detail="Invalid or expired reset token")

    user.hashed_password = hash_password(data.new_password)

    # Clean up used token
    await db.delete(reset_entry)
    await db.flush()

    logger.info("password_reset_completed", user_id=user.id)
    return {"message": "Password has been reset successfully"}


@router.post("/change-password")
async def change_password(
    data: ChangePasswordRequest,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Change password for the currently authenticated user.

    Requires a valid JWT token. Updates the password to the new value.
    """
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.hashed_password = hash_password(data.new_password)
    await db.flush()

    logger.info("password_changed", user_id=user.id)
    return {"message": "Password updated successfully"}
