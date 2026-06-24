from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from src.database import get_db
from src.models.user import User
from src.schemas.user import UserCreate, UserResponse
from src.auth.security import hash_password, verify_password, create_access_token
from src.middleware.rate_limit import login_rate_limiter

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
    # Check rate limit before attempting authentication
    is_allowed, retry_after = login_rate_limiter.check_rate_limit(email)
    if not is_allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    result = await db.execute(select(User).where(User.email == email))
    user = result.scalar_one_or_none()
    if not user or not verify_password(password, user.hashed_password):
        login_rate_limiter.record_failure(email)
        raise HTTPException(status_code=401, detail="Invalid credentials")

    login_rate_limiter.record_success(email)
    token = create_access_token({"sub": user.id})
    return {"access_token": token, "token_type": "bearer"}
