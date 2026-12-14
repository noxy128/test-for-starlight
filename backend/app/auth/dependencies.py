"""FastAPI dependencies for authentication and authorization."""

from datetime import datetime
from typing import Optional, Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import JWTError, jwt
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_async_session
from app.auth.models import User, UserRole, UserStatus, APIKey, RefreshToken
from app.auth.utils import verify_token, hash_token, decode_token


# Security scheme
security = HTTPBearer(auto_error=False)
optional_security = HTTPBearer(auto_error=False)


async def get_current_user_from_token(
    credentials: Optional[HTTPAuthorizationCredentials],
    db: AsyncSession,
) -> Optional[User]:
    """Get user from JWT access token (Bearer token)."""
    if not credentials:
        return None

    payload = verify_token(credentials.credentials, "access")
    if not payload:
        return None

    user_id = payload.get("sub")
    if not user_id:
        return None

    try:
        user_uuid = UUID(user_id)
    except ValueError:
        return None

    result = await db.execute(
        select(User).where(User.id == user_uuid)
    )
    user = result.scalar_one_or_none()

    if not user:
        return None

    if user.status != UserStatus.ACTIVE:
        return None

    return user


async def get_current_user_from_api_key(
    credentials: Optional[HTTPAuthorizationCredentials],
    db: AsyncSession,
) -> Optional[User]:
    """Get user from API key (Bearer token with at_ prefix)."""
    if not credentials:
        return None

    token = credentials.credentials
    if not token.startswith("at_"):
        return None

    # Extract prefix (at_xxxxxxxx)
    parts = token.split("_")
    if len(parts) < 3:
        return None

    key_prefix = f"{parts[0]}_{parts[1]}"
    key_hash = hash_token(token)

    result = await db.execute(
        select(APIKey)
        .where(APIKey.key_prefix == key_prefix)
        .where(APIKey.key_hash == key_hash)
        .where(APIKey.is_active == True)
    )
    api_key = result.scalar_one_or_none()

    if not api_key:
        return None

    # Check expiration
    if api_key.expires_at and api_key.expires_at < datetime.utcnow():
        return None

    # Get user
    result = await db.execute(
        select(User)
        .where(User.id == api_key.user_id)
        .where(User.status == UserStatus.ACTIVE)
    )
    user = result.scalar_one_or_none()

    return user


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
) -> User:
    """
    Get current authenticated user from either JWT or API key.
    Checks access_token cookie first, then Authorization header.
    Raises 401 if not authenticated.
    """
    # Try access_token cookie first (for cookie-based auth)
    access_token = await get_access_token_from_cookie(request)
    credentials = None
    if access_token:
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=access_token)
    else:
        # Try Authorization header
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:]
            credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    # Try JWT first
    user = await get_current_user_from_token(credentials, db)

    # Fall back to API key
    if not user:
        user = await get_current_user_from_api_key(credentials, db)

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return user


async def get_current_active_user(
    current_user: User = Depends(get_current_user),
) -> User:
    """Get current active user (additional check)."""
    if current_user.status != UserStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not active",
        )
    return current_user


async def get_current_admin_user(
    current_user: User = Depends(get_current_active_user),
) -> User:
    """Get current user with admin role."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return current_user


async def get_optional_user(
    request: Request,
    db: AsyncSession = Depends(get_async_session),
) -> Optional[User]:
    """Get current user if authenticated, otherwise None."""
    # Try access_token cookie first (for cookie-based auth)
    access_token = await get_access_token_from_cookie(request)
    credentials = None
    if access_token:
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=access_token)
    else:
        # Try Authorization header
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            token = auth_header[7:]
            credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

    user = await get_current_user_from_token(credentials, db)
    if not user:
        user = await get_current_user_from_api_key(credentials, db)

    return user


# Cookie-based refresh token handling
async def get_refresh_token_from_cookie(request: Request) -> Optional[str]:
    """Extract refresh token from httpOnly cookie."""
    return request.cookies.get(settings.REFRESH_TOKEN_COOKIE_NAME)


async def get_access_token_from_cookie(request: Request) -> Optional[str]:
    """Extract access token from httpOnly cookie."""
    return request.cookies.get(settings.ACCESS_TOKEN_COOKIE_NAME)


async def set_refresh_token_cookie(
    response: Response,
    refresh_token: str,
    expires_at: datetime,
    remember_me: bool = False,
) -> None:
    """Set refresh token in httpOnly cookie."""
    from datetime import timezone
    max_age = int((expires_at - datetime.now(timezone.utc)).total_seconds())
    if remember_me:
        max_age = settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS * 24 * 60 * 60

    response.set_cookie(
        key=settings.REFRESH_TOKEN_COOKIE_NAME,
        value=refresh_token,
        max_age=max_age,
        httponly=settings.REFRESH_TOKEN_COOKIE_HTTPONLY,
        secure=settings.REFRESH_TOKEN_COOKIE_SECURE,
        samesite=settings.REFRESH_TOKEN_COOKIE_SAMESITE,
        domain=settings.REFRESH_TOKEN_COOKIE_DOMAIN,
        path=settings.REFRESH_TOKEN_COOKIE_PATH,
    )


async def set_access_token_cookie(
    response: Response,
    access_token: str,
    max_age: int = None,
) -> None:
    """Set access token in httpOnly cookie."""
    if max_age is None:
        max_age = settings.ACCESS_TOKEN_COOKIE_MAX_AGE

    response.set_cookie(
        key=settings.ACCESS_TOKEN_COOKIE_NAME,
        value=access_token,
        max_age=max_age,
        httponly=settings.ACCESS_TOKEN_COOKIE_HTTPONLY,
        secure=settings.ACCESS_TOKEN_COOKIE_SECURE,
        samesite=settings.ACCESS_TOKEN_COOKIE_SAMESITE,
        domain=settings.ACCESS_TOKEN_COOKIE_DOMAIN,
        path=settings.ACCESS_TOKEN_COOKIE_PATH,
    )


async def clear_refresh_token_cookie(response: Response) -> None:
    """Clear refresh token cookie."""
    response.delete_cookie(
        key=settings.REFRESH_TOKEN_COOKIE_NAME,
        domain=settings.REFRESH_TOKEN_COOKIE_DOMAIN,
        path=settings.REFRESH_TOKEN_COOKIE_PATH,
    )


async def clear_access_token_cookie(response: Response) -> None:
    """Clear access token cookie."""
    response.delete_cookie(
        key=settings.ACCESS_TOKEN_COOKIE_NAME,
        domain=settings.ACCESS_TOKEN_COOKIE_DOMAIN,
        path=settings.ACCESS_TOKEN_COOKIE_PATH,
    )


# Rate limiting key func
async def rate_limit_key_func(request: Request) -> str:
    """Generate rate limit key from user or IP."""
    user = await get_optional_user(request, next(get_async_session()))
    if user:
        return f"user:{user.id}"
    return f"ip:{request.client.host}"