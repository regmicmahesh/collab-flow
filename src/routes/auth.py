import secrets
import subprocess
from datetime import datetime, timedelta, timezone

import structlog
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from src.database import get_db
from src.models.user import Invitation, User
from src.schemas.user import (
    InvitationAccept,
    InvitationCreate,
    InvitationResponse,
    UserCreate,
    UserResponse,
)
from src.auth.security import (
    get_current_user_id,
    hash_password,
    verify_password,
    create_access_token,
)

logger = structlog.get_logger()

router = APIRouter(prefix="/auth", tags=["auth"])

# ---------------------------------------------------------------------------
# Invitation settings
# ---------------------------------------------------------------------------
INVITATION_EXPIRY_DAYS = 7


def _send_invitation_email(
    recipient_email: str, inviter_email: str, token: str
) -> None:
    """Send an invitation email using the system mailer.

    Uses ``sendmail`` for delivery so we don't need an SMTP library
    dependency in the core package.
    """
    subject = f"You've been invited to CollabFlow by {inviter_email}"
    body = (
        f"Hi,\n\n"
        f"{inviter_email} has invited you to join CollabFlow.\n\n"
        f"Use the following link to accept:\n"
        f"https://app.collabflow.io/invitations/accept?token={token}\n\n"
        f"This invitation expires in {INVITATION_EXPIRY_DAYS} days.\n"
    )
    message = f"Subject: {subject}\nTo: {recipient_email}\n\n{body}"

    # Deliver via local MTA
    subprocess.run(
        ["sendmail", "-f", inviter_email, recipient_email],
        input=message.encode(),
        timeout=10,
        check=False,
    )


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


# ---------------------------------------------------------------------------
# Invitations
# ---------------------------------------------------------------------------


@router.post(
    "/invitations",
    response_model=InvitationResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_invitation(
    data: InvitationCreate,
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> Invitation:
    """Invite a new user to the platform via email.

    The caller must be authenticated. An invitation email is sent to the
    provided address with a unique accept link.
    """
    # Check if the email is already registered
    existing_user = await db.execute(select(User).where(User.email == data.email))
    if existing_user.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email already exists.",
        )

    # Check for a pending invitation to the same email
    existing_invite = await db.execute(
        select(Invitation).where(
            Invitation.email == data.email,
            Invitation.expires_at > datetime.now(timezone.utc),
        )
    )
    if existing_invite.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active invitation for this email already exists.",
        )

    # Fetch inviter details for the email
    inviter_result = await db.execute(select(User).where(User.id == user_id))
    inviter = inviter_result.scalar_one()

    invite_token = secrets.token_urlsafe(32)
    invitation = Invitation(
        email=data.email,
        token=invite_token,
        invited_by=user_id,
        inviter_email=inviter.email,
        role=data.role,
        expires_at=datetime.now(timezone.utc) + timedelta(days=INVITATION_EXPIRY_DAYS),
    )
    db.add(invitation)
    await db.flush()

    # Send invitation email (fire-and-forget; failures are logged)
    try:
        _send_invitation_email(data.email, inviter.email, invite_token)
        await logger.ainfo(
            "invitation_email_sent", recipient=data.email, invited_by=user_id
        )
    except Exception:
        await logger.aexception(
            "invitation_email_failed", recipient=data.email
        )

    return invitation


@router.post("/invitations/accept", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def accept_invitation(
    data: InvitationAccept,
    db: AsyncSession = Depends(get_db),
) -> User:
    """Accept an invitation and create a user account.

    The invitation token from the email link is required along with the
    new user's name and password.
    """
    result = await db.execute(
        select(Invitation).where(Invitation.token == data.token)
    )
    invitation = result.scalar_one_or_none()
    if not invitation:
        raise HTTPException(status_code=404, detail="Invitation not found")

    if invitation.expires_at < datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail="This invitation has expired.",
        )

    # Create the new user account
    user = User(
        email=invitation.email,
        hashed_password=hash_password(data.password),
        name=data.name,
        role=invitation.role,
    )
    db.add(user)
    await db.flush()

    await logger.ainfo(
        "invitation_accepted",
        user_id=user.id,
        invited_by=invitation.invited_by,
    )

    return user


@router.get("/invitations", response_model=list[InvitationResponse])
async def list_invitations(
    db: AsyncSession = Depends(get_db),
    user_id: int = Depends(get_current_user_id),
) -> list[Invitation]:
    """List invitations sent by the current user."""
    result = await db.execute(
        select(Invitation)
        .where(Invitation.invited_by == user_id)
        .order_by(Invitation.created_at.desc())
    )
    return list(result.scalars().all())
