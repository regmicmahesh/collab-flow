from datetime import datetime, timedelta, timezone
from jose import JWTError, jwt
from passlib.context import CryptContext
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def hash_password(password: str) -> str:
    """Hash a plaintext password."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict, expires_delta: timedelta | None = None) -> str:
    """Create a JWT access token."""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (expires_delta or timedelta(minutes=settings.access_token_expire_minutes))
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.jwt_secret, algorithm=settings.jwt_algorithm)


async def _authenticate_api_key(api_key: str, db: AsyncSession) -> int | None:
    """Validate an API key and return the associated user ID."""
    from src.models.api_key import ApiKey

    result = await db.execute(
        select(ApiKey).where(ApiKey.key == api_key, ApiKey.is_active.is_(True))
    )
    key_record = result.scalar_one_or_none()
    if not key_record:
        return None

    # Check expiry
    if key_record.expires_at and key_record.expires_at < datetime.now(timezone.utc):
        return None

    # Update last used timestamp
    key_record.last_used_at = datetime.now(timezone.utc)
    return key_record.user_id


async def get_current_user_id(
    request: Request,
    token: str | None = Depends(oauth2_scheme),
) -> int:
    """Extract and validate user ID from JWT token or API key.

    Supports two authentication methods:
    1. Bearer token (JWT) via Authorization header
    2. API key via X-API-Key header
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )

    # Try API key authentication first
    api_key = request.headers.get("X-API-Key")
    if api_key:
        from src.database import get_db

        async for db in get_db():
            user_id = await _authenticate_api_key(api_key, db)
            if user_id is not None:
                return user_id
        raise credentials_exception

    # Fall back to JWT authentication
    if not token:
        raise credentials_exception

    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        user_id: int | None = payload.get("sub")
        if user_id is None:
            raise credentials_exception
        return user_id
    except JWTError:
        raise credentials_exception
