"""Dashboard API routes for user dashboard."""

from datetime import datetime, timedelta, timezone
from typing import Optional, List
from fastapi import APIRouter, Depends, Query, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, desc
from pydantic import BaseModel, EmailStr, field_validator

from app.auth.dependencies import get_current_user
from app.database import get_async_session
from app.auth.models import User, APIKey, UsageLog, Plan

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


# ========================================
# Schemas
# ========================================

class UsageStatsResponse(BaseModel):
    tokens_remaining: int
    requests_today: int
    avg_latency_ms: Optional[int] = None
    active_api_keys: int


class ActivityItem(BaseModel):
    id: str
    type: str
    title: str
    description: Optional[str] = None
    created_at: datetime
    metadata: Optional[dict] = None


class ModelInfo(BaseModel):
    id: str
    name: str
    provider: str


class UsageSummaryResponse(BaseModel):
    daily: List[dict]
    total_tokens: int
    total_requests: float
    total_cost: float


class UsageDetailItem(BaseModel):
    date: str
    model_name: str
    requests: int
    input_tokens: int
    output_tokens: int
    cost: float


class UsageDetailResponse(BaseModel):
    items: List[UsageDetailItem]
    total: int
    page: int
    page_size: int
    total_pages: int


class ApiKeyResponse(BaseModel):
    id: str
    name: str
    prefix: str
    suffix: str
    full_key: Optional[str] = None
    is_active: bool
    expires_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None
    created_at: datetime


class CreateApiKeyRequest(BaseModel):
    name: str
    expires_in_days: int = 0
    rate_limited: bool = True


class CreateApiKeyResponse(BaseModel):
    id: str
    name: str
    prefix: str
    suffix: str
    full_key: str
    is_active: bool
    expires_at: Optional[datetime] = None
    created_at: datetime


class PlanResponse(BaseModel):
    id: int
    name: str
    description: str
    price_monthly: float
    tokens_included: Optional[int] = None
    models_access: List[str] = []
    features: dict = {}
    is_popular: bool = False
    is_current: bool = False
    models_count: int = 0


class CurrentPlanResponse(BaseModel):
    id: int
    plan_id: str
    plan_name: str
    description: str
    price_monthly: float
    tokens_included: Optional[int] = None
    models_access: List[str] = []
    status: str
    current_period_end: Optional[datetime] = None


class BillingHistoryItem(BaseModel):
    id: str
    description: str
    amount: float
    currency: str
    status: str
    created_at: datetime
    receipt_url: Optional[str] = None


class UserProfileResponse(BaseModel):
    id: str
    email: EmailStr
    name: Optional[str] = None
    avatar_url: Optional[str] = None


class UpdateProfileRequest(BaseModel):
    name: Optional[str] = None
    email: Optional[EmailStr] = None
    avatar_url: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str
    new_password_confirm: str

    @field_validator('new_password_confirm')
    @classmethod
    def passwords_match(cls, v, info):
        if 'new_password' in info.data and v != info.data['new_password']:
            raise ValueError('Passwords do not match')
        return v


class NotificationPreferencesRequest(BaseModel):
    newsletter: bool = False
    usage_alerts: bool = True
    receipts: bool = True


class DeleteAccountRequest(BaseModel):
    email: EmailStr


# ========================================
# Dashboard Endpoints
# ========================================

@router.get("/stats", response_model=UsageStatsResponse)
async def get_usage_stats(
    period: str = Query("month", pattern="^(day|week|month|year)$"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get usage statistics for the dashboard overview."""
    # Calculate date range
    now = datetime.now(timezone.utc)
    if period == "day":
        start_date = now - timedelta(days=1)
    elif period == "week":
        start_date = now - timedelta(weeks=1)
    elif period == "month":
        start_date = now - timedelta(days=30)
    else:
        start_date = now - timedelta(days=365)

    # Get tokens remaining from user's balance
    tokens_remaining = current_user.tokens_balance or 0

    # Get requests today
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    requests_result = await db.execute(
        select(func.count(UsageLog.id)).where(
            and_(
                UsageLog.user_id == current_user.id,
                UsageLog.created_at >= today_start
            )
        )
    )
    requests_today = requests_result.scalar() or 0

    # Get average latency
    latency_result = await db.execute(
        select(func.avg(UsageLog.latency_ms)).where(
            and_(
                UsageLog.user_id == current_user.id,
                UsageLog.created_at >= start_date,
                UsageLog.latency_ms.is_not(None)
            )
        )
    )
    avg_latency = latency_result.scalar()
    avg_latency_ms = int(avg_latency) if avg_latency else None

    # Get active API keys count
    keys_result = await db.execute(
        select(func.count(APIKey.id)).where(
            and_(
                APIKey.user_id == current_user.id,
                APIKey.is_active == True
            )
        )
    )
    active_api_keys = keys_result.scalar() or 0

    return UsageStatsResponse(
        tokens_remaining=tokens_remaining,
        requests_today=requests_today,
        avg_latency_ms=avg_latency_ms,
        active_api_keys=active_api_keys
    )


@router.get("/activity", response_model=List[ActivityItem])
async def get_recent_activity(
    limit: int = Query(10, ge=1, le=50),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get recent user activity."""
    # Get recent usage logs
    result = await db.execute(
        select(UsageLog)
        .where(UsageLog.user_id == current_user.id)
        .order_by(desc(UsageLog.created_at))
        .limit(limit)
    )
    logs = result.scalars().all()

    activities = []
    for log in logs:
        activities.append(ActivityItem(
            id=str(log.id),
            type="request",
            title=f"Запрос к {log.model_name}",
            description=f"{log.prompt_tokens + log.completion_tokens} токенов",
            created_at=log.created_at,
            metadata={
                "tokens": log.prompt_tokens + log.completion_tokens,
                "model": log.model,
                "cost": float(log.cost_cents) / 100 if log.cost_cents else 0
            }
        ))

    # If no logs, return empty list
    return activities


@router.get("/models", response_model=List[ModelInfo])
async def get_available_models(
    current_user: User = Depends(get_current_user),
):
    """Get available AI models for the user's plan."""
    # Return mock models - in production this would be based on user's subscription
    models = [
        {"id": "gpt-4o", "name": "GPT-4o", "provider": "OpenAI"},
        {"id": "gpt-4o-mini", "name": "GPT-4o Mini", "provider": "OpenAI"},
        {"id": "claude-3-5-sonnet", "name": "Claude 3.5 Sonnet", "provider": "Anthropic"},
        {"id": "claude-3-haiku", "name": "Claude 3 Haiku", "provider": "Anthropic"},
        {"id": "gemini-1.5-pro", "name": "Gemini 1.5 Pro", "provider": "Google"},
        {"id": "gemini-1.5-flash", "name": "Gemini 1.5 Flash", "provider": "Google"},
        {"id": "llama-3.1-405b", "name": "Llama 3.1 405B", "provider": "Meta"},
        {"id": "mistral-large", "name": "Mistral Large", "provider": "Mistral"},
    ]
    return [ModelInfo(**m) for m in models]


@router.get("/usage/summary", response_model=UsageSummaryResponse)
async def get_usage_summary(
    period: str = Query("week", pattern="^(day|week|month|year)$"),
    model: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get usage summary for charts."""
    now = datetime.now(timezone.utc)
    if period == "day":
        start_date = now - timedelta(days=1)
        days = 1
    elif period == "week":
        start_date = now - timedelta(weeks=1)
        days = 7
    elif period == "month":
        start_date = now - timedelta(days=30)
        days = 30
    else:
        start_date = now - timedelta(days=365)
        days = 365

    # Build query
    query = select(
        func.date(UsageLog.created_at).label("date"),
        func.count(UsageLog.id).label("requests"),
        func.sum(UsageLog.prompt_tokens).label("input_tokens"),
        func.sum(UsageLog.completion_tokens).label("output_tokens"),
        func.sum(UsageLog.cost_cents).label("cost"),
    ).where(
        and_(
            UsageLog.user_id == current_user.id,
            UsageLog.created_at >= start_date
        )
    ).group_by(func.date(UsageLog.created_at)).order_by(func.date(UsageLog.created_at))

    if model:
        query = query.where(UsageLog.model_name == model)

    result = await db.execute(query)
    rows = result.all()

    # Build daily data
    daily = []
    for row in rows:
        daily.append({
            "date": row.date.isoformat() if row.date else "",
            "requests": row.requests or 0,
            "input_tokens": row.input_tokens or 0,
            "output_tokens": row.output_tokens or 0,
            "cost": float(row.cost) / 100 if row.cost else 0.0
        })

    # Fill missing dates
    date_map = {d["date"]: d for d in daily}
    filled_daily = []
    for i in range(days):
        d = (now - timedelta(days=days - 1 - i)).date().isoformat()
        if d in date_map:
            filled_daily.append(date_map[d])
        else:
            filled_daily.append({
                "date": d,
                "requests": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "cost": 0.0
            })

    total_tokens = sum(d["input_tokens"] + d["output_tokens"] for d in filled_daily)
    total_requests = sum(d["requests"] for d in filled_daily)
    total_cost = sum(d["cost"] for d in filled_daily)

    return UsageSummaryResponse(
        daily=filled_daily,
        total_tokens=total_tokens,
        total_requests=total_requests,
        total_cost=total_cost
    )


@router.get("/usage/details", response_model=UsageDetailResponse)
async def get_usage_details(
    period: str = Query("week", pattern="^(day|week|month|year)$"),
    model: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get detailed usage logs with pagination."""
    now = datetime.now(timezone.utc)
    if period == "day":
        start_date = now - timedelta(days=1)
    elif period == "week":
        start_date = now - timedelta(weeks=1)
    elif period == "month":
        start_date = now - timedelta(days=30)
    else:
        start_date = now - timedelta(days=365)

    query = select(UsageLog).where(
        and_(
            UsageLog.user_id == current_user.id,
            UsageLog.created_at >= start_date
        )
    ).order_by(desc(UsageLog.created_at))

    if model:
        query = query.where(UsageLog.model_name == model)

    # Get total count
    count_result = await db.execute(
        select(func.count()).select_from(query.subquery())
    )
    total = count_result.scalar() or 0

    # Apply pagination
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    logs = result.scalars().all()

    items = [
        UsageDetailItem(
            date=log.created_at.date().isoformat(),
            model_name=log.model,
            requests=1,
            input_tokens=log.prompt_tokens,
            output_tokens=log.completion_tokens,
            cost=float(log.cost_cents) / 100 if log.cost_cents else 0.0
        )
        for log in logs
    ]

    total_pages = (total + page_size - 1) // page_size

    return UsageDetailResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        total_pages=total_pages
    )


@router.get("/usage/export")
async def export_usage_csv(
    period: str = Query("week", pattern="^(day|week|month|year)$"),
    model: Optional[str] = Query(None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Export usage data as CSV."""
    now = datetime.now(timezone.utc)
    if period == "day":
        start_date = now - timedelta(days=1)
    elif period == "week":
        start_date = now - timedelta(weeks=1)
    elif period == "month":
        start_date = now - timedelta(days=30)
    else:
        start_date = now - timedelta(days=365)

    query = select(UsageLog).where(
        and_(
            UsageLog.user_id == current_user.id,
            UsageLog.created_at >= start_date
        )
    ).order_by(UsageLog.created_at)

    if model:
        query = query.where(UsageLog.model_name == model)

    result = await db.execute(query)
    logs = result.scalars().all()

    # Generate CSV
    lines = ["Date,Model,Requests,Input Tokens,Output Tokens,Cost (USD)"]
    for log in logs:
        lines.append(
            f"{log.created_at.date().isoformat()},{log.model},1,"
            f"{log.prompt_tokens},{log.completion_tokens},{float(log.cost_cents) / 100 if log.cost_cents else 0.0}"
        )

    csv_content = "\n".join(lines)
    return {"csv": csv_content}


# ========================================
# API Keys Endpoints
# ========================================

@router.get("/api-keys", response_model=List[ApiKeyResponse])
async def get_api_keys(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get user's API keys."""
    result = await db.execute(
        select(APIKey)
        .where(APIKey.user_id == current_user.id)
        .order_by(desc(APIKey.created_at))
    )
    keys = result.scalars().all()

    return [
        ApiKeyResponse(
            id=str(k.id),
            name=k.name,
            prefix=k.key_prefix,
            suffix=k.key_hash[-4:] if k.key_hash else "****",
            full_key=k.key_hash if not k.is_active else None,  # Only show full key if inactive (for demo)
            is_active=k.is_active,
            expires_at=k.expires_at,
            last_used_at=k.last_used_at,
            created_at=k.created_at
        )
        for k in keys
    ]


@router.post("/api-keys", response_model=CreateApiKeyResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    data: CreateApiKeyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Create a new API key."""
    import secrets
    import hashlib

    # Generate key
    raw_key = f"sk-{secrets.token_urlsafe(32)}"
    key_hash = hashlib.sha256(raw_key.encode()).hexdigest()
    prefix = raw_key[:12]  # e.g., "sk-abcdefghij"

    expires_at = None
    if data.expires_in_days > 0:
        expires_at = datetime.now(timezone.utc) + timedelta(days=data.expires_in_days)

    api_key = APIKey(
        user_id=current_user.id,
        name=data.name,
        key_hash=key_hash,
        key_prefix=prefix,
        is_active=True,
        expires_at=expires_at,
        rate_limit_rpm=100 if data.rate_limited else None,
        rate_limit_rpd=1000 if data.rate_limited else None,
    )

    db.add(api_key)
    await db.commit()
    await db.refresh(api_key)

    return CreateApiKeyResponse(
        id=str(api_key.id),
        name=api_key.name,
        prefix=api_key.key_prefix,
        suffix=raw_key[-4:],
        full_key=raw_key,  # Only returned once
        is_active=api_key.is_active,
        expires_at=api_key.expires_at,
        created_at=api_key.created_at
    )


@router.delete("/api-keys/{key_id}")
async def revoke_api_key(
    key_id: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Revoke an API key."""
    result = await db.execute(
        select(APIKey).where(
            and_(
                APIKey.id == key_id,
                APIKey.user_id == current_user.id
            )
        )
    )
    api_key = result.scalar_one_or_none()

    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")

    api_key.is_active = False
    await db.commit()

    return {"message": "API key revoked"}


# ========================================
# Subscription Endpoints
# ========================================

@router.get("/subscription/current", response_model=Optional[CurrentPlanResponse])
async def get_current_plan(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get user's current subscription plan."""
    if not current_user.current_plan_id:
        return None

    result = await db.execute(
        select(Plan).where(Plan.id == current_user.current_plan_id)
    )
    plan = result.scalar_one_or_none()

    if not plan:
        return None

    # Check subscription status
    subscription_status = current_user.subscription_status or "inactive"
    current_period_end = current_user.subscription_expires_at

    return CurrentPlanResponse(
        id=plan.id,
        plan_id=f"plan_{plan.id}",
        plan_name=plan.name,
        description=plan.description,
        price_monthly=float(plan.price_monthly) / 100 if plan.price_monthly else 0,
        tokens_included=plan.tokens_per_month,
        models_access=list(plan.features.get("models", [])) if plan.features else [],
        status=subscription_status,
        current_period_end=current_period_end
    )


@router.get("/subscription/plans", response_model=List[PlanResponse])
async def get_available_plans(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get available subscription plans."""
    result = await db.execute(
        select(Plan).where(Plan.is_active == True).order_by(Plan.price_monthly)
    )
    plans = result.scalars().all()

    plan_responses = []
    for plan in plans:
        plan_responses.append(PlanResponse(
            id=plan.id,
            name=plan.name,
            description=plan.description,
            price_monthly=float(plan.price_monthly) / 100 if plan.price_monthly else 0,
            tokens_included=plan.tokens_per_month,
            models_access=list(plan.features.get("models", [])) if plan.features else [],
            features=plan.features or {},
            is_popular=plan.is_popular,
            is_current=plan.id == current_user.current_plan_id,
            models_count=len(plan.features.get("models", [])) if plan.features else 0
        ))

    return plan_responses


@router.post("/subscription/checkout")
async def create_checkout_session(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Create a checkout session for subscription."""
    # In production, integrate with Stripe/Paddle/etc.
    # For now, return a mock URL
    result = await db.execute(select(Plan).where(Plan.id == plan_id))
    plan = result.scalar_one_or_none()

    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")

    return {"checkout_url": f"https://checkout.example.com/plan/{plan_id}?user={current_user.id}"}


@router.get("/subscription/history", response_model=List[BillingHistoryItem])
async def get_billing_history(
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Get billing history."""
    # Mock data for now
    return []


@router.post("/subscription/cancel")
async def cancel_subscription(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Cancel current subscription."""
    # In production, cancel with payment provider
    if current_user.current_plan_id:
        current_user.subscription_status = "cancelled"
        current_user.auto_renew = False
        await db.commit()

    return {"message": "Subscription cancelled"}


# ========================================
# Profile Endpoints
# ========================================

@router.get("/profile", response_model=UserProfileResponse)
async def get_profile(
    current_user: User = Depends(get_current_user),
):
    """Get current user profile."""
    return UserProfileResponse(
        id=str(current_user.id),
        email=current_user.email,
        name=current_user.full_name,
        avatar_url=current_user.avatar_url
    )


@router.patch("/profile", response_model=UserProfileResponse)
async def update_profile(
    data: UpdateProfileRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Update user profile."""
    if data.name is not None:
        current_user.full_name = data.name
    if data.email is not None:
        # Check if email is already taken
        result = await db.execute(
            select(User).where(and_(User.email == data.email, User.id != current_user.id))
        )
        if result.scalar_one_or_none():
            raise HTTPException(status_code=409, detail="Email already registered")
        current_user.email = data.email
        current_user.is_verified = False  # Require re-verification
    if data.avatar_url is not None:
        current_user.avatar_url = data.avatar_url

    await db.commit()
    await db.refresh(current_user)

    return UserProfileResponse(
        id=str(current_user.id),
        email=current_user.email,
        name=current_user.full_name,
        avatar_url=current_user.avatar_url
    )


@router.post("/profile/avatar")
async def upload_avatar(
    # In production, handle file upload
    current_user: User = Depends(get_current_user),
):
    """Upload user avatar."""
    # Mock implementation - in production, upload to S3/CDN
    return {"avatar_url": f"https://api.dicebear.com/7.x/avataaars/svg?seed={current_user.email}"}


@router.post("/profile/password")
async def change_password(
    data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Change user password."""
    from app.auth.utils import verify_password, hash_password

    if not verify_password(data.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect")

    current_user.hashed_password = hash_password(data.new_password)
    await db.commit()

    return {"message": "Password changed successfully"}


@router.patch("/profile/notifications")
async def update_notification_preferences(
    data: NotificationPreferencesRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Update notification preferences."""
    # In production, store in user preferences table
    return {"message": "Notification preferences updated"}


@router.delete("/profile")
async def delete_account(
    data: DeleteAccountRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_async_session),
):
    """Delete user account."""
    if data.email != current_user.email:
        raise HTTPException(status_code=400, detail="Email does not match")

    # Soft delete - mark as deleted
    current_user.status = "deleted"  # This would need to be added to UserStatus enum
    current_user.email = f"deleted_{current_user.id}@deleted"
    await db.commit()

    return {"message": "Account deleted"}
