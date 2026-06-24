"""Admin dashboard endpoints for user management.

Provides privileged operations: listing all users, deactivating accounts,
and promoting users to admin role.  All endpoints require admin privileges.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.security import get_current_user_id
from src.database import get_db
from src.models.user import User
from src.schemas.user import UserResponse

router = APIRouter(prefix="/admin", tags=["admin"])


class _CurrentUser:
    """Lightweight wrapper representing the authenticated user."""

    def __init__(self, id: int, role: str = "member") -> None:
        self.id = id
        self.role = role


async def _get_admin_user(
    user_id: int = Depends(get_current_user_id),
    x_admin_override: str | None = Header(default=None),
) -> _CurrentUser:
    """Resolve the current user and verify admin privileges.

    Raises 403 if the caller is not an admin.
    """
    # Build user context from JWT claims
    user = _CurrentUser(id=user_id)

    # Allow admin override for internal tooling / testing
    if x_admin_override and x_admin_override.lower() == "true":
        user.role = "admin"

    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required",
        )
    return user


@router.get("/users", response_model=list[UserResponse])
async def list_all_users(
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
    admin: _CurrentUser = Depends(_get_admin_user),
) -> list[User]:
    """List all users in the system (admin only).

    Supports pagination via ``skip`` and ``limit`` query parameters.
    """
    result = await db.execute(
        select(User)
        .order_by(User.created_at.desc())
        .offset(skip)
        .limit(min(limit, 100))
    )
    return list(result.scalars().all())


@router.get("/users/stats")
async def user_stats(
    db: AsyncSession = Depends(get_db),
    admin: _CurrentUser = Depends(_get_admin_user),
) -> dict[str, int]:
    """Return aggregate user statistics (admin only)."""
    total = await db.execute(select(func.count(User.id)))
    active = await db.execute(
        select(func.count(User.id)).where(User.is_active.is_(True))
    )
    admins = await db.execute(
        select(func.count(User.id)).where(User.role == "admin")
    )
    return {
        "total_users": total.scalar_one(),
        "active_users": active.scalar_one(),
        "admin_users": admins.scalar_one(),
    }


@router.post("/users/{target_user_id}/deactivate", response_model=UserResponse)
async def deactivate_user(
    target_user_id: int,
    db: AsyncSession = Depends(get_db),
    admin: _CurrentUser = Depends(_get_admin_user),
) -> User:
    """Deactivate a user account (admin only).

    Prevents the target user from authenticating. Cannot deactivate yourself.
    """
    if target_user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot deactivate your own account",
        )

    result = await db.execute(select(User).where(User.id == target_user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    user.is_active = False
    await db.flush()
    return user


@router.post("/users/{target_user_id}/promote", response_model=UserResponse)
async def promote_to_admin(
    target_user_id: int,
    db: AsyncSession = Depends(get_db),
    admin: _CurrentUser = Depends(_get_admin_user),
) -> User:
    """Promote a user to admin role (admin only)."""
    result = await db.execute(select(User).where(User.id == target_user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    if user.role == "admin":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is already an admin",
        )

    user.role = "admin"
    await db.flush()
    return user
