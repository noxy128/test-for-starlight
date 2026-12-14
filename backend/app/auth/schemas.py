"""Pydantic schemas for authentication and user management."""

from datetime import datetime
from typing import Optional, List, Dict, Any
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field, field_validator, ConfigDict


# ========================================
# Base schemas
# ========================================

class BaseSchema(BaseModel):
    """Base schema with common configuration."""

    model_config = ConfigDict(
        from_attributes=True,
        populate_by_name=True,
        str_strip_whitespace=True,
    )


# ========================================
# User schemas
# ========================================

class UserBase(BaseSchema):
    """Base user schema."""

    email: EmailStr = Field(..., description="User email address")
    full_name: Optional[str] = Field(None, max_length=255, description="Full name")
    avatar_url: Optional[str] = Field(None, max_length=500, description="Avatar URL")


class UserCreate(UserBase):
    """Schema for user registration."""

    password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="Password (min 8 characters)",
    )
    password_confirm: str = Field(..., description="Password confirmation")

    @field_validator("password_confirm")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if info.data.get("password") != v:
            raise ValueError("Passwords do not match")
        return v


class UserUpdate(BaseSchema):
    """Schema for user profile update."""

    full_name: Optional[str] = Field(None, max_length=255)
    avatar_url: Optional[str] = Field(None, max_length=500)


class UserPasswordUpdate(BaseSchema):
    """Schema for password change."""

    current_password: str = Field(..., description="Current password")
    new_password: str = Field(..., min_length=8, max_length=128, description="New password")
    new_password_confirm: str = Field(..., description="New password confirmation")

    @field_validator("new_password_confirm")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if info.data.get("new_password") != v:
            raise ValueError("Passwords do not match")
        return v


class UserResponse(UserBase):
    """Schema for user response."""

    id: UUID
    role: str
    status: str
    is_verified: bool
    email_verified_at: Optional[datetime]
    last_login_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class UserListResponse(BaseSchema):
    """Schema for paginated user list."""

    users: List[UserResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# ========================================
# Auth schemas
# ========================================

class TokenBase(BaseSchema):
    """Base token schema."""

    access_token: str = Field(..., description="JWT access token")
    token_type: str = Field(default="bearer", description="Token type")
    expires_in: int = Field(..., description="Access token lifetime in seconds")


class TokenResponse(TokenBase):
    """Token response with user info."""

    user: UserResponse
    refresh_token: Optional[str] = Field(None, description="Refresh token (only on login)")


class LoginRequest(BaseSchema):
    """Login request schema."""

    email: EmailStr = Field(..., description="User email")
    password: str = Field(..., description="User password")
    remember_me: bool = Field(default=False, description="Extend refresh token expiry")


class RegisterRequest(UserCreate):
    """Registration request schema (extends UserCreate)."""

    # Additional fields for registration
    terms_accepted: bool = Field(
        ...,
        description="Terms of service acceptance",
    )

    @field_validator("terms_accepted")
    @classmethod
    def terms_must_be_accepted(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Terms must be accepted")
        return v


class RefreshRequest(BaseSchema):
    """Token refresh request."""

    refresh_token: Optional[str] = Field(None, description="Refresh token (from cookie or body)")


class LogoutRequest(BaseSchema):
    """Logout request."""

    revoke_all: bool = Field(default=False, description="Revoke all user sessions")


class ForgotPasswordRequest(BaseSchema):
    """Forgot password request."""

    email: EmailStr = Field(..., description="User email")


class ResetPasswordRequest(BaseSchema):
    """Reset password request."""

    token: str = Field(..., description="Reset token from email")
    new_password: str = Field(..., min_length=8, max_length=128)
    new_password_confirm: str = Field(...)

    @field_validator("new_password_confirm")
    @classmethod
    def passwords_match(cls, v: str, info) -> str:
        if info.data.get("new_password") != v:
            raise ValueError("Passwords do not match")
        return v


class VerifyEmailRequest(BaseSchema):
    """Verify email request."""

    token: str = Field(..., description="Verification token from email")


# ========================================
# API Key schemas
# ========================================

class APIKeyBase(BaseSchema):
    """Base API key schema."""

    name: str = Field(..., min_length=1, max_length=100, description="Key name")
    description: Optional[str] = Field(None, max_length=500, description="Key description")
    rate_limit_rpm: Optional[int] = Field(None, ge=1, le=10000, description="Requests per minute limit")
    rate_limit_rpd: Optional[int] = Field(None, ge=1, le=1000000, description="Requests per day limit")
    allowed_ips: Optional[List[str]] = Field(None, description="Allowed IP CIDR ranges")
    allowed_domains: Optional[List[str]] = Field(None, description="Allowed domains")
    allowed_models: Optional[List[str]] = Field(None, description="Allowed models")
    monthly_spend_limit: Optional[int] = Field(None, ge=1, description="Monthly spend limit in USD cents")
    expires_at: Optional[datetime] = Field(None, description="Expiration date")


class APIKeyCreate(APIKeyBase):
    """Create API key request."""


class APIKeyUpdate(BaseSchema):
    """Update API key request."""

    name: Optional[str] = Field(None, min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    is_active: Optional[bool] = None
    rate_limit_rpm: Optional[int] = Field(None, ge=1, le=10000)
    rate_limit_rpd: Optional[int] = Field(None, ge=1, le=1000000)
    allowed_ips: Optional[List[str]] = None
    allowed_domains: Optional[List[str]] = None
    allowed_models: Optional[List[str]] = None
    monthly_spend_limit: Optional[int] = Field(None, ge=1)
    expires_at: Optional[datetime] = None


class APIKeyResponse(BaseSchema):
    """API key response (without full key)."""

    id: UUID
    name: str
    description: Optional[str]
    key_prefix: str
    is_active: bool
    rate_limit_rpm: Optional[int]
    rate_limit_rpd: Optional[int]
    allowed_ips: Optional[List[str]]
    allowed_domains: Optional[List[str]]
    allowed_models: Optional[List[str]]
    monthly_spend_limit: Optional[int]
    last_used_at: Optional[datetime]
    last_used_ip: Optional[str]
    expires_at: Optional[datetime]
    revoked_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class APIKeyCreateResponse(APIKeyResponse):
    """API key creation response (includes full key)."""

    key: str = Field(..., description="Full API key (shown only once)")


class APIKeyListResponse(BaseSchema):
    """Paginated API key list."""

    api_keys: List[APIKeyResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# ========================================
# Usage schemas
# ========================================

class UsageLogResponse(BaseSchema):
    """Usage log entry."""

    id: UUID
    model: str
    endpoint: str
    method: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    cost_cents: int
    status_code: int
    latency_ms: int
    ip_address: Optional[str]
    error_code: Optional[str]
    error_message: Optional[str]
    created_at: datetime


class UsageStatsResponse(BaseSchema):
    """Usage statistics."""

    total_requests: int
    total_tokens: int
    total_cost_cents: int
    by_model: Dict[str, Dict[str, Any]]
    by_endpoint: Dict[str, Dict[str, Any]]
    by_day: List[Dict[str, Any]]


class UsageListResponse(BaseSchema):
    """Paginated usage logs."""

    usage_logs: List[UsageLogResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


# ========================================
# Billing schemas
# ========================================

class BillingHistoryResponse(BaseSchema):
    """Billing history entry."""

    id: UUID
    type: str  # subscription, topup, refund, usage
    amount_cents: int
    currency: str
    status: str
    description: Optional[str]
    invoice_url: Optional[str]
    created_at: datetime


class BillingListResponse(BaseSchema):
    """Paginated billing history."""

    history: List[BillingHistoryResponse]
    total: int
    page: int
    page_size: int
    total_pages: int


class SubscriptionResponse(BaseSchema):
    """Current subscription info."""

    plan: str  # free, starter, pro, enterprise
    status: str  # active, canceled, past_due, trialing
    current_period_start: datetime
    current_period_end: datetime
    cancel_at_period_end: bool
    tokens_included: int
    tokens_used: int
    tokens_remaining: int


# ========================================
# Health check
# ========================================

class HealthResponse(BaseSchema):
    """Health check response."""

    status: str
    version: str
    environment: str
    database: str
    redis: str
    timestamp: datetime