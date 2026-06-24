from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, update

from src.database import get_db
from src.models.session import UserSession
from src.schemas.session import SessionResponse, SessionRevokeResponse
from src.auth.security import get_current_user_id

router = APIRouter(prefix="/sessions", tags=["sessions"])


@router.get("/", response_model=list[SessionResponse])
async def list_sessions(
    user_id: int,
    db: AsyncSession = Depends(get_db),
    _current_user: int = Depends(get_current_user_id),
) -> list[UserSession]:
    """List all active sessions for a user.

    Returns session details including device info and last activity
    to help users identify and manage their active sessions.
    """
    result = await db.execute(
        select(UserSession)
        .where(UserSession.user_id == user_id, UserSession.is_active.is_(True))
        .order_by(UserSession.last_activity.desc())
    )
    return list(result.scalars().all())


@router.get("/current", response_model=SessionResponse)
async def get_current_session(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> UserSession:
    """Get details of the current active session."""
    # Extract JTI from current token to find this session
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    from jose import jwt
    from src.config import settings
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    jti = payload.get("jti")

    if not jti:
        raise HTTPException(status_code=400, detail="Token missing session identifier")

    result = await db.execute(
        select(UserSession).where(
            UserSession.token_jti == jti,
            UserSession.user_id == user_id,
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.delete("/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_session(
    session_id: int,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> None:
    """Revoke a specific session."""
    result = await db.execute(
        select(UserSession).where(
            UserSession.id == session_id,
            UserSession.user_id == user_id,
        )
    )
    session = result.scalar_one_or_none()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    await db.delete(session)


@router.post("/revoke-others", response_model=SessionRevokeResponse)
async def revoke_other_sessions(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> dict:
    """Revoke all sessions except the current one.

    This removes session records from the database for all other
    active sessions belonging to the current user.
    """
    # Get current session JTI
    token = request.headers.get("Authorization", "").replace("Bearer ", "")
    from jose import jwt
    from src.config import settings
    payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
    current_jti = payload.get("jti")

    if not current_jti:
        raise HTTPException(status_code=400, detail="Token missing session identifier")

    # Delete all other sessions for this user
    result = await db.execute(
        delete(UserSession).where(
            UserSession.user_id == user_id,
            UserSession.token_jti != current_jti,
        )
    )

    revoked_count = result.rowcount
    return {
        "revoked_count": revoked_count,
        "message": f"Successfully revoked {revoked_count} other session(s)",
    }
