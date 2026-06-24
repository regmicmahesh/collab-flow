"""User preferences endpoints.

Allows users to store and retrieve per-user settings such as UI theme,
notification preferences, timezone, etc.
"""

from __future__ import annotations

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, delete
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.security import get_current_user_id
from src.database import get_db
from src.models.preference import UserPreference
from src.schemas.preference import (
    PreferenceBulkUpdate,
    PreferenceCreate,
    PreferenceResponse,
)

logger = structlog.get_logger()

router = APIRouter(prefix="/preferences", tags=["preferences"])


@router.get(
    "/users/{user_id}",
    response_model=list[PreferenceResponse],
)
async def get_user_preferences(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    _current_user: int = Depends(get_current_user_id),
) -> list[UserPreference]:
    """Retrieve all preferences for a user.

    Requires authentication. Preferences are returned as a list of
    key/value pairs.
    """
    result = await db.execute(
        select(UserPreference)
        .where(UserPreference.user_id == user_id)
        .order_by(UserPreference.key)
    )
    return list(result.scalars().all())


@router.get(
    "/users/{user_id}/{key}",
    response_model=PreferenceResponse,
)
async def get_user_preference_by_key(
    user_id: int,
    key: str,
    db: AsyncSession = Depends(get_db),
    _current_user: int = Depends(get_current_user_id),
) -> UserPreference:
    """Retrieve a single preference by key for a user."""
    result = await db.execute(
        select(UserPreference).where(
            UserPreference.user_id == user_id,
            UserPreference.key == key,
        )
    )
    pref = result.scalar_one_or_none()
    if not pref:
        raise HTTPException(status_code=404, detail="Preference not found")
    return pref


@router.put(
    "/me",
    response_model=PreferenceResponse,
)
async def set_preference(
    data: PreferenceCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> UserPreference:
    """Create or update a preference for the current user.

    If a preference with the same key already exists it will be updated;
    otherwise a new entry is created (upsert semantics).
    """
    result = await db.execute(
        select(UserPreference).where(
            UserPreference.user_id == user_id,
            UserPreference.key == data.key,
        )
    )
    pref = result.scalar_one_or_none()

    if pref:
        pref.value = data.value
    else:
        pref = UserPreference(user_id=user_id, key=data.key, value=data.value)
        db.add(pref)

    await db.flush()

    logger.info("preference_set", user_id=user_id, key=data.key)
    return pref


@router.put(
    "/me/bulk",
    response_model=list[PreferenceResponse],
)
async def set_preferences_bulk(
    data: PreferenceBulkUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[UserPreference]:
    """Create or update multiple preferences at once for the current user."""
    results: list[UserPreference] = []

    for item in data.preferences:
        result = await db.execute(
            select(UserPreference).where(
                UserPreference.user_id == user_id,
                UserPreference.key == item.key,
            )
        )
        pref = result.scalar_one_or_none()

        if pref:
            pref.value = item.value
        else:
            pref = UserPreference(user_id=user_id, key=item.key, value=item.value)
            db.add(pref)

        results.append(pref)

    await db.flush()

    logger.info("preferences_bulk_set", user_id=user_id, count=len(results))
    return results


@router.delete(
    "/me/{key}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_preference(
    key: str,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    """Delete a specific preference for the current user."""
    result = await db.execute(
        select(UserPreference).where(
            UserPreference.user_id == user_id,
            UserPreference.key == key,
        )
    )
    pref = result.scalar_one_or_none()
    if not pref:
        raise HTTPException(status_code=404, detail="Preference not found")

    await db.delete(pref)
    logger.info("preference_deleted", user_id=user_id, key=key)
