"""Authentication router: register, login, refresh, logout, me, API keys."""

from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_async_session
from app.auth.models import User, UserRole, UserStatus, RefreshToken, APIKey
from app.auth.schemas import (
    UserResponse,
    UserCreate,
    UserUpdate,
    UserPasswordUpdate,
    TokenResponse,
    LoginRequest,
    RegisterRequest,
    RefreshRequest,
    LogoutRequest,
    ForgotPasswordRequest,
    ResetPasswordRequest,
    VerifyEmailRequest,
    APIKeyCreate,
    APIKeyUpdate,
    APIKeyResponse,
    APIKeyCreateResponse,
    APIKeyListResponse,
)
from app.auth.utils import (
    hash_password,
    verify_password,
    create_access_token,
    create_refresh_token,
    generate_api_key,
    hash_token,
    verify_token,
)
from app.auth.dependencies import (
    get_current_user,
    get_current_active_user,
    get_current_admin_user,
    get_refresh_token_from_cookie,
    get_access_token_from_cookie,
    set_refresh_token_cookie,
    set_access_token_cookie,
    clear_refresh_token_cookie,
    clear_access_token_cookie,
)

router = APIRouter(prefix="/auth", tags=["auth"])

# Security scheme for Swagger
security = HTTPBearer(auto_error=False)


# ========================================
# Helper functions
# ========================================

async def _create_tokens(
    user: User,
    response: Response,
    db: AsyncSession,
    remember_me: bool = False,
    api_key_id: Optional[str] = None,
) -> TokenResponse:
    """Create access and refresh tokens for user."""
    roles = [user.role.value] if user.role else []

    access_token = create_access_token(
        subject=str(user.id),
        roles=roles,
        api_key_id=api_key_id,
    )

    refresh_token, expires_at = create_refresh_token(
        subject=str(user.id),
        expires_delta=timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS * (30 if remember_me else 1)),
    )

    # Store refresh token hash in DB
    token_hash = hash_token(refresh_token)
    db_refresh_token = RefreshToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    db.add(db_refresh_token)
    await db.flush()

    # Set cookies
    await set_refresh_token_cookie(response, refresh_token, expires_at, remember_me)
    await set_access_token_cookie(response, access_token)

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
        refresh_token=refresh_token,  # Only returned on login/register
    )


# ========================================
# Register
# ========================================

@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register new user",
)
async def register(
    request: Request,
    response: Response,
    data: RegisterRequest,
    db: AsyncSession = Depends(get_async_session),
):
    """Register a new user account."""
    # Check if email exists
    result = await db.execute(
        select(User).where(User.email == data.email)
    )
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    # Create user
    hashed_password = hash_password(data.password)
    user = User(
        email=data.email,
        hashed_password=hashed_password,
        full_name=data.full_name,
        status=UserStatus.PENDING_VERIFICATION,
        is_verified=False,
    )
    db.add(user)
    await db.flush()

    # Create refresh token
    refresh_token, expires_at = create_refresh_token(subject=str(user.id))
    token_hash = hash_token(refresh_token)
    db_refresh_token = RefreshToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expires_at,
    )
    db.add(db_refresh_token)

    await db.commit()
    await db.refresh(user)

    access_token = create_access_token(
        subject=str(user.id),
        roles=[user.role.value],
    )

    # Set cookies
    await set_refresh_token_cookie(response, refresh_token, expires_at)
    await set_access_token_cookie(response, access_token)

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        expires_in=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserResponse.model_validate(user),
        refresh_token=refresh_token,
    )


# ========================================
# Login
# ========================================

@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Login user",
)
async def login(
    request: Request,
    response: Response,
    data: LoginRequest,
    db: AsyncSession = Depends(get_async_session),
):
    """Authenticate user and return tokens."""
    # Find user
    result = await db.execute(
        select(User).where(User.email == data.email)
    )
    user = result.scalar_one_or_none()

    if not user or not verify_password(data.password, user.hashed_password):
        # Increment failed attempts
        if user:
            user.failed_login_attempts += 1
            if user.failed_login_attempts >= 5:
                user.locked_until = datetime.now(timezone.utc) + timedelta(minutes=15)
            await db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    # Check account status
    if user.status != UserStatus.ACTIVE:
        if user.status == UserStatus.PENDING_VERIFICATION:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Email not verified. Check your inbox.",
            )
        elif user.status == UserStatus.SUSPENDED:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account suspended. Contact support.",
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is not active",
            )

    # Check lockout
    if user.locked_until and user.locked_until > datetime.now(timezone.utc):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed attempts. Try again later.",
        )

    # Reset failed attempts on successful login
    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = datetime.now(timezone.utc)
    user.last_login_ip = request.client.host if request.client else None
    # Refresh user to get updated_at from DB (onupdate=func.now())
    await db.refresh(user)
    # Commit handled by dependency

    return await _create_tokens(user, response, db, data.remember_me)


# ========================================
# Refresh Token
# ========================================

@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh access token",
)
async def refresh(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_async_session),
    refresh_token: Optional[str] = Depends(get_refresh_token_from_cookie),
    body: Optional[RefreshRequest] = None,
):
    """Refresh access token using refresh token (cookie or body)."""
    token = refresh_token or (body.refresh_token if body else None)

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token not provided",
        )

    # Verify token
    payload = verify_token(token, "refresh")
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token",
        )

    # Check token in DB (rotation)
    token_hash = hash_token(token)
    result = await db.execute(
        select(RefreshToken)
        .where(RefreshToken.token_hash == token_hash)
        .where(RefreshToken.revoked_at.is_(None))
        .where(RefreshToken.expires_at > datetime.now(timezone.utc))
    )
    db_token = result.scalar_one_or_none()

    if not db_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token revoked or not found",
        )

    # Get user
    result = await db.execute(
        select(User).where(User.id == db_token.user_id)
    )
    user = result.scalar_one_or_none()

    if not user or user.status != UserStatus.ACTIVE:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    # Revoke old token (rotation)
    db_token.revoked_at = datetime.now(timezone.utc)

    # Create new tokens
    return await _create_tokens(user, response, db)


# ========================================
# Logout
# ========================================

@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Logout user",
)
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_async_session),
    body: Optional[LogoutRequest] = None,
    current_user: Optional[User] = Depends(get_current_user),
    refresh_token: Optional[str] = Depends(get_refresh_token_from_cookie),
):
    """Logout user and revoke refresh token."""
    if current_user and refresh_token:
        token_hash = hash_token(refresh_token)
        result = await db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        )
        db_token = result.scalar_one_or_none()
        if db_token:
            db_token.revoked_at = datetime.now(timezone.utc)
            await db.commit()

    if body and body.revoke_all and current_user:
        # Revoke all user's refresh tokens
        result = await db.execute(
            select(RefreshToken).where(
                RefreshToken.user_id == current_user.id,
                RefreshToken.revoked_at.is_(None),
            )
        )
        for token in result.scalars().all():
            token.revoked_at = datetime.now(timezone.utc)
        await db.commit()

    await clear_refresh_token_cookie(response)
    await clear_access_token_cookie(response)


# ========================================
# Current User
# ========================================

@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current user profile",
)
async def get_me(
    current_user: User = Depends(get_current_active_user),
):
    """Get current authenticated user profile."""
    return UserResponse.model_validate(current_user)


@router.patch(
    "/me",
    response_model=UserResponse,
    summary="Update current user profile",
)
async def update_me(
    data: UserUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Update current user profile."""
    if data.full_name is not None:
        current_user.full_name = data.full_name
    if data.avatar_url is not None:
        current_user.avatar_url = data.avatar_url

    current_user.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(current_user)

    return UserResponse.model_validate(current_user)


@router.post(
    "/me/avatar",
    response_model=UserResponse,
    summary="Upload avatar",
)
async def upload_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Upload user avatar."""
    # In production: upload to S3/CDN and return URL
    # For now, simulate with a placeholder
    avatar_url = f"https://api.dicebear.com/7.x/avataaars/svg?seed={current_user.id}"
    current_user.avatar_url = avatar_url
    current_user.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(current_user)

    return UserResponse.model_validate(current_user)


@router.patch(
    "/me/password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Change password",
)
async def change_password(
    data: UserPasswordUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Change current user password."""
    if not verify_password(data.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect",
        )

    current_user.hashed_password = hash_password(data.new_password)
    current_user.updated_at = datetime.now(timezone.utc)
    await db.commit()


# ========================================
# Password Reset (stubs)
# ========================================

@router.post(
    "/forgot-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Request password reset",
)
async def forgot_password(
    data: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_async_session),
):
    """Request password reset email (stub)."""
    # In production: generate reset token, send email
    # For now: always succeed to prevent email enumeration
    pass


@router.post(
    "/reset-password",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Reset password with token",
)
async def reset_password(
    data: ResetPasswordRequest,
    db: AsyncSession = Depends(get_async_session),
):
    """Reset password using token from email (stub)."""
    # In production: verify token, update password
    pass


@router.post(
    "/verify-email",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Verify email address",
)
async def verify_email(
    data: VerifyEmailRequest,
    db: AsyncSession = Depends(get_async_session),
):
    """Verify email using token (stub)."""
    # In production: verify token, update user.is_verified
    pass


# ========================================
# API Keys
# ========================================

@router.post(
    "/api-keys",
    response_model=APIKeyCreateResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create API key",
)
async def create_api_key(
    data: APIKeyCreate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Create a new API key for the current user."""
    full_key, key_prefix, key_hash = generate_api_key()

    api_key = APIKey(
        user_id=current_user.id,
        name=data.name,
        description=data.description,
        key_prefix=key_prefix,
        key_hash=key_hash,
        rate_limit_rpm=data.rate_limit_rpm,
        rate_limit_rpd=data.rate_limit_rpd,
        allowed_ips=str(data.allowed_ips) if data.allowed_ips else None,
        allowed_domains=str(data.allowed_domains) if data.allowed_domains else None,
        allowed_models=str(data.allowed_models) if data.allowed_models else None,
        monthly_spend_limit=data.monthly_spend_limit,
        expires_at=data.expires_at,
    )
    db.add(api_key)
    await db.commit()
    await db.refresh(api_key)

    return APIKeyCreateResponse(
        **APIKeyResponse.model_validate(api_key).model_dump(),
        key=full_key,
    )


@router.get(
    "/api-keys",
    response_model=APIKeyListResponse,
    summary="List API keys",
)
async def list_api_keys(
    page: int = 1,
    page_size: int = 20,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_session),
):
    """List current user's API keys."""
    offset = (page - 1) * page_size

    # Total count
    total_result = await db.execute(
        select(func.count(APIKey.id)).where(APIKey.user_id == current_user.id)
    )
    total = total_result.scalar_one()

    # Paginated results
    result = await db.execute(
        select(APIKey)
        .where(APIKey.user_id == current_user.id)
        .order_by(APIKey.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    api_keys = result.scalars().all()

    return APIKeyListResponse(
        api_keys=[APIKeyResponse.model_validate(k) for k in api_keys],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size,
    )


@router.get(
    "/api-keys/{key_id}",
    response_model=APIKeyResponse,
    summary="Get API key details",
)
async def get_api_key(
    key_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get API key details (without full key)."""
    result = await db.execute(
        select(APIKey).where(
            APIKey.id == key_id,
            APIKey.user_id == current_user.id,
        )
    )
    api_key = result.scalar_one_or_none()

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found",
        )

    return APIKeyResponse.model_validate(api_key)


@router.patch(
    "/api-keys/{key_id}",
    response_model=APIKeyResponse,
    summary="Update API key",
)
async def update_api_key(
    key_id: UUID,
    data: APIKeyUpdate,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Update API key settings."""
    result = await db.execute(
        select(APIKey).where(
            APIKey.id == key_id,
            APIKey.user_id == current_user.id,
        )
    )
    api_key = result.scalar_one_or_none()

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found",
        )

    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if field in ("allowed_ips", "allowed_domains", "allowed_models") and value is not None:
            value = str(value)
        setattr(api_key, field, value)

    api_key.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(api_key)

    return APIKeyResponse.model_validate(api_key)


@router.delete(
    "/api-keys/{key_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke API key",
)
async def revoke_api_key(
    key_id: UUID,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Revoke (soft delete) an API key."""
    result = await db.execute(
        select(APIKey).where(
            APIKey.id == key_id,
            APIKey.user_id == current_user.id,
        )
    )
    api_key = result.scalar_one_or_none()

    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found",
        )

    api_key.revoked_at = datetime.now(timezone.utc)
    api_key.is_active = False
    await db.commit()


# Import for type hints
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession