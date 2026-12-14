from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from app.database import get_async_session as get_db
from app.auth.models import Plan, User
from app.auth.dependencies import get_current_active_user, get_current_admin_user as get_current_admin
from pydantic import BaseModel, ConfigDict
from typing import Optional, List, Dict, Any, Generic, TypeVar
from datetime import datetime


T = TypeVar('T')

class PaginatedResponse(BaseModel, Generic[T]):
    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int


router = APIRouter(prefix="/plans", tags=["plans"])


# Schemas
class PlanBase(BaseModel):
    slug: str
    name: str
    description: Optional[str] = None
    price_monthly: int
    price_yearly: int
    currency: str = "RUB"
    tokens_per_month: int
    images_per_month: int
    video_minutes_per_month: int
    audio_minutes_per_month: int
    api_requests_per_day: int
    priority: int
    features: Dict[str, Any] = {}
    is_active: bool = True
    is_popular: bool = False
    sort_order: int = 0


class PlanCreate(PlanBase):
    pass


class PlanUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    price_monthly: Optional[int] = None
    price_yearly: Optional[int] = None
    currency: Optional[str] = None
    tokens_per_month: Optional[int] = None
    images_per_month: Optional[int] = None
    video_minutes_per_month: Optional[int] = None
    audio_minutes_per_month: Optional[int] = None
    api_requests_per_day: Optional[int] = None
    priority: Optional[int] = None
    features: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None
    is_popular: Optional[bool] = None
    sort_order: Optional[int] = None


class PlanResponse(PlanBase):
    id: int
    created_at: datetime
    updated_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


class SubscriptionRequest(BaseModel):
    plan_id: int
    billing_cycle: str = "monthly"  # monthly or yearly
    payment_method_id: Optional[str] = None  # For Stripe/YooKassa


class SubscriptionResponse(BaseModel):
    success: bool
    message: str
    subscription_id: Optional[int] = None
    client_token: Optional[str] = None  # For payment widget


# Public endpoints
@router.get("", response_model=List[PlanResponse])
async def list_plans(
    active_only: bool = True,
    db: AsyncSession = Depends(get_db)
):
    """List all plans."""
    query = select(Plan).order_by(Plan.sort_order, Plan.price_monthly)
    if active_only:
        query = query.where(Plan.is_active == True)
    
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/{plan_id}", response_model=PlanResponse)
async def get_plan(
    plan_id: int,
    db: AsyncSession = Depends(get_db)
):
    """Get plan by ID."""
    result = await db.execute(select(Plan).where(Plan.id == plan_id))
    plan = result.scalar_one_or_none()
    
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    
    return plan


@router.get("/slug/{slug}", response_model=PlanResponse)
async def get_plan_by_slug(
    slug: str,
    db: AsyncSession = Depends(get_db)
):
    """Get plan by slug."""
    result = await db.execute(select(Plan).where(Plan.slug == slug))
    plan = result.scalar_one_or_none()
    
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    
    return plan


# User subscription endpoints
@router.post("/subscribe", response_model=SubscriptionResponse)
async def subscribe(
    request: SubscriptionRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Subscribe to a plan."""
    # Get plan
    result = await db.execute(select(Plan).where(Plan.id == request.plan_id, Plan.is_active == True))
    plan = result.scalar_one_or_none()
    
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    
    # Calculate amount
    if request.billing_cycle == "yearly":
        amount = plan.price_yearly
    else:
        amount = plan.price_monthly
    
    # In production: create payment intent with Stripe/YooKassa
    # For now, simulate successful subscription
    
    # Update user
    current_user.current_plan_id = plan.id
    current_user.subscription_status = "active"
    current_user.auto_renew = True
    
    # Set expiry (30 days for monthly, 365 for yearly)
    from datetime import datetime, timedelta, timezone
    if request.billing_cycle == "yearly":
        current_user.subscription_expires_at = datetime.now(timezone.utc) + timedelta(days=365)
    else:
        current_user.subscription_expires_at = datetime.now(timezone.utc) + timedelta(days=30)
    
    # Add tokens
    current_user.tokens_balance += plan.tokens_per_month
    current_user.tokens_total_earned += plan.tokens_per_month
    
    await db.commit()
    
    return SubscriptionResponse(
        success=True,
        message=f"Successfully subscribed to {plan.name}",
        subscription_id=plan.id
    )


@router.post("/cancel", response_model=SubscriptionResponse)
async def cancel_subscription(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Cancel subscription (disable auto-renewal)."""
    if not current_user.current_plan_id:
        raise HTTPException(status_code=400, detail="No active subscription")
    
    current_user.auto_renew = False
    current_user.subscription_status = "cancelled"
    await db.commit()
    
    return SubscriptionResponse(
        success=True,
        message="Subscription cancelled. Access continues until end of billing period."
    )


@router.post("/reactivate", response_model=SubscriptionResponse)
async def reactivate_subscription(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Reactivate cancelled subscription."""
    if not current_user.current_plan_id:
        raise HTTPException(status_code=400, detail="No subscription to reactivate")
    
    if current_user.subscription_status != "cancelled":
        raise HTTPException(status_code=400, detail="Subscription is not cancelled")
    
    current_user.auto_renew = True
    current_user.subscription_status = "active"
    await db.commit()
    
    return SubscriptionResponse(
        success=True,
        message="Subscription reactivated."
    )


@router.get("/me/current", response_model=PlanResponse)
async def get_my_plan(
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get current user's plan."""
    if not current_user.current_plan_id:
        raise HTTPException(status_code=404, detail="No active subscription")
    
    result = await db.execute(select(Plan).where(Plan.id == current_user.current_plan_id))
    plan = result.scalar_one_or_none()
    
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    
    return plan


# Admin endpoints
@router.post("", response_model=PlanResponse, status_code=status.HTTP_201_CREATED)
async def create_plan(
    plan_data: PlanCreate,
    current_user: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Create a new plan (admin only)."""
    # Check slug uniqueness
    result = await db.execute(select(Plan).where(Plan.slug == plan_data.slug))
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Plan slug already exists")
    
    plan = Plan(**plan_data.model_dump())
    db.add(plan)
    await db.commit()
    await db.refresh(plan)
    
    return plan


@router.patch("/{plan_id}", response_model=PlanResponse)
async def update_plan(
    plan_id: int,
    plan_update: PlanUpdate,
    current_user: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Update a plan (admin only)."""
    result = await db.execute(select(Plan).where(Plan.id == plan_id))
    plan = result.scalar_one_or_none()
    
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    
    update_data = plan_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(plan, field, value)
    
    plan.updated_at = datetime.now()
    await db.commit()
    await db.refresh(plan)
    
    return plan


@router.delete("/{plan_id}", response_model=dict)
async def delete_plan(
    plan_id: int,
    current_user: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Delete a plan (admin only)."""
    result = await db.execute(select(Plan).where(Plan.id == plan_id))
    plan = result.scalar_one_or_none()
    
    if not plan:
        raise HTTPException(status_code=404, detail="Plan not found")
    
    # Check if any users are on this plan
    user_result = await db.execute(select(User).where(User.current_plan_id == plan_id))
    if user_result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="Cannot delete plan with active subscribers")
    
    await db.delete(plan)
    await db.commit()
    
    return {"message": "Plan deleted"}