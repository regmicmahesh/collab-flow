from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from src.database import get_db
from src.models.user import User
from src.schemas.user import UserCreate, UserResponse
from src.auth.security import hash_password, verify_password, create_access_token
from src.services.audit import record_audit_event

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(user_data: UserCreate, request: Request, db: AsyncSession = Depends(get_db)) -> User:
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

    await record_audit_event(
        db,
        action="user.register",
        resource_type="user",
        resource_id=user.id,
        user_id=user.id,
        request=request,
    )

    return user


@router.post("/login")
async def login(email: str, password: str, request: Request, db: AsyncSession = Depends(get_db)) -> dict:
    """Authenticate and receive an access token."""
    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token({"sub": user.id})

    await record_audit_event(
        db,
        action="user.login",
        resource_type="user",
        resource_id=user.id,
        user_id=user.id,
        request=request,
    )

    return {"access_token": token, "token_type": "bearer"}
