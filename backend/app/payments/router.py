from fastapi import APIRouter, Depends, HTTPException, Request, Header
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.auth.models import User, Invoice, InvoiceStatus, Plan
from app.auth.dependencies import get_current_active_user, get_current_admin
from app.auth.schemas import PaginatedResponse
from pydantic import BaseModel, ConfigDict
from typing import Optional, List
from datetime import datetime, timezone, timedelta
import uuid


router = APIRouter(prefix="/payments", tags=["payments"])


# Schemas
class PaymentInitRequest(BaseModel):
    plan_id: int
    billing_cycle: str = "monthly"  # monthly, yearly
    payment_method: str = "yookassa"  # yookassa, stripe, crypto
    return_url: Optional[str] = None


class PaymentInitResponse(BaseModel):
    payment_id: str
    payment_url: str
    amount: int
    currency: str
    expires_at: datetime


class InvoiceResponse(BaseModel):
    id: int
    invoice_number: str
    amount: int
    currency: str
    status: str
    plan_name: Optional[str]
    billing_cycle: str
    payment_method: Optional[str]
    paid_at: Optional[datetime]
    created_at: datetime
    expires_at: Optional[datetime]
    
    model_config = ConfigDict(from_attributes=True)


class WebhookRequest(BaseModel):
    event: str
    object: dict


# Payment providers (stubs)
async def create_yookassa_payment(
    amount: int,
    currency: str,
    description: str,
    return_url: str,
    metadata: dict
) -> dict:
    """Create YooKassa payment."""
    # In production: use yookassa SDK
    # from yookassa import Payment
    # payment = Payment.create({...})
    return {
        "id": f"yo_{uuid.uuid4().hex[:24]}",
        "confirmation": {"confirmation_url": f"https://yookassa.ru/checkout/{uuid.uuid4().hex}"},
        "amount": {"value": f"{amount/100:.2f}", "currency": currency},
        "status": "pending",
        "expires_at": datetime.now(timezone.utc) + timedelta(hours=24)
    }


async def create_stripe_payment(
    amount: int,
    currency: str,
    description: str,
    return_url: str,
    metadata: dict
) -> dict:
    """Create Stripe payment intent."""
    # In production: use stripe SDK
    # import stripe
    # intent = stripe.PaymentIntent.create(...)
    return {
        "id": f"pi_{uuid.uuid4().hex[:24]}",
        "client_secret": f"pi_{uuid.uuid4().hex}_secret_{uuid.uuid4().hex[:16]}",
        "amount": amount,
        "currency": currency.lower(),
        "status": "requires_payment_method",
        "expires_at": datetime.now(timezone.utc) + timedelta(hours=24)
    }


# Endpoints
@router.post("/init", response_model=PaymentInitResponse)
async def init_payment(
    request: PaymentInitRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Initialize payment for plan subscription."""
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
    
    currency = plan.currency
    
    # Generate invoice number
    invoice_number = f"INV-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"
    
    # Create invoice
    invoice = Invoice(
        user_id=current_user.id,
        invoice_number=invoice_number,
        amount=amount,
        currency=currency,
        status=InvoiceStatus.PENDING,
        plan_id=plan.id,
        billing_cycle=request.billing_cycle,
        payment_method=request.payment_method,
        description=f"Subscription to {plan.name} ({request.billing_cycle})",
        expires_at=datetime.now(timezone.utc) + timedelta(hours=24)
    )
    db.add(invoice)
    await db.flush()
    
    # Create payment with provider
    return_url = request.return_url or f"{request.payment_method}://return"
    
    if request.payment_method == "yookassa":
        payment = await create_yookassa_payment(
            amount, currency,
            f"Subscription to {plan.name}",
            return_url,
            {"invoice_id": invoice.id, "user_id": current_user.id}
        )
        payment_url = payment["confirmation"]["confirmation_url"]
        payment_id = payment["id"]
    elif request.payment_method == "stripe":
        payment = await create_stripe_payment(
            amount, currency,
            f"Subscription to {plan.name}",
            return_url,
            {"invoice_id": invoice.id, "user_id": current_user.id}
        )
        payment_url = f"stripe://pay?client_secret={payment['client_secret']}"
        payment_id = payment["id"]
    else:
        raise HTTPException(status_code=400, detail="Unsupported payment method")
    
    # Update invoice with payment ID
    invoice.payment_id = payment_id
    await db.commit()
    
    return PaymentInitResponse(
        payment_id=payment_id,
        payment_url=payment_url,
        amount=amount,
        currency=currency,
        expires_at=invoice.expires_at
    )


@router.get("/invoices", response_model=PaginatedResponse)
async def list_invoices(
    page: int = 1,
    page_size: int = 20,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """List user's invoices."""
    from sqlalchemy import func
    
    count_result = await db.execute(
        select(func.count(Invoice.id)).where(Invoice.user_id == current_user.id)
    )
    total = count_result.scalar()
    
    offset = (page - 1) * page_size
    result = await db.execute(
        select(Invoice)
        .where(Invoice.user_id == current_user.id)
        .order_by(Invoice.created_at.desc())
        .offset(offset)
        .limit(page_size)
    )
    items = result.scalars().all()
    
    return PaginatedResponse(
        items=[InvoiceResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size
    )


@router.get("/invoices/{invoice_id}", response_model=InvoiceResponse)
async def get_invoice(
    invoice_id: int,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get invoice by ID."""
    result = await db.execute(
        select(Invoice).where(Invoice.id == invoice_id, Invoice.user_id == current_user.id)
    )
    invoice = result.scalar_one_or_none()
    
    if not invoice:
        raise HTTPException(status_code=404, detail="Invoice not found")
    
    return InvoiceResponse.model_validate(invoice)


@router.post("/webhook/yookassa")
async def yookassa_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
    yookassa_signature: Optional[str] = Header(None, alias="X-YooKassa-Signature")
):
    """YooKassa webhook handler."""
    # In production: verify signature
    # import hmac, hashlib
    # expected = hmac.new(settings.yookassa_secret.encode(), body, hashlib.sha256).hexdigest()
    
    body = await request.json()
    event = body.get("event")
    payment = body.get("object", {})
    payment_id = payment.get("id")
    status = payment.get("status")
    
    # Find invoice
    result = await db.execute(select(Invoice).where(Invoice.payment_id == payment_id))
    invoice = result.scalar_one_or_none()
    
    if not invoice:
        return {"status": "ignored"}
    
    if event == "payment.succeeded" and status == "succeeded":
        invoice.status = InvoiceStatus.PAID
        invoice.paid_at = datetime.now(timezone.utc)
        invoice.payment_data = payment
        
        # Activate subscription
        user_result = await db.execute(select(User).where(User.id == invoice.user_id))
        user = user_result.scalar_one_or_none()
        
        if user and invoice.plan_id:
            plan_result = await db.execute(select(Plan).where(Plan.id == invoice.plan_id))
            plan = plan_result.scalar_one_or_none()
            
            if plan:
                user.current_plan_id = plan.id
                user.subscription_status = "active"
                user.auto_renew = True
                
                # Set expiry
                days = 365 if invoice.billing_cycle == "yearly" else 30
                user.subscription_expires_at = datetime.now(timezone.utc) + timedelta(days=days)
                
                # Add tokens
                user.tokens_balance += plan.tokens_per_month
                user.tokens_total_earned += plan.tokens_per_month
        
        await db.commit()
    
    elif event == "payment.canceled" or (event == "payment.waiting_for_capture" and status == "canceled"):
        invoice.status = InvoiceStatus.CANCELLED
        await db.commit()
    
    return {"status": "ok"}


@router.post("/webhook/stripe")
async def stripe_webhook(
    request: Request,
    db: AsyncSession = Depends(get_db),
    stripe_signature: Optional[str] = Header(None, alias="Stripe-Signature")
):
    """Stripe webhook handler."""
    # In production: verify signature
    # import stripe
    # event = stripe.Webhook.construct_event(payload, sig_header, settings.stripe_webhook_secret)
    
    body = await request.json()
    event_type = body.get("type")
    payment_intent = body.get("data", {}).get("object", {})
    payment_id = payment_intent.get("id")
    status = payment_intent.get("status")
    
    # Find invoice
    result = await db.execute(select(Invoice).where(Invoice.payment_id == payment_id))
    invoice = result.scalar_one_or_none()
    
    if not invoice:
        return {"status": "ignored"}
    
    if event_type == "payment_intent.succeeded" and status == "succeeded":
        invoice.status = InvoiceStatus.PAID
        invoice.paid_at = datetime.now(timezone.utc)
        invoice.payment_data = payment_intent
        
        # Activate subscription (same logic as above)
        user_result = await db.execute(select(User).where(User.id == invoice.user_id))
        user = user_result.scalar_one_or_none()
        
        if user and invoice.plan_id:
            plan_result = await db.execute(select(Plan).where(Plan.id == invoice.plan_id))
            plan = plan_result.scalar_one_or_none()
            
            if plan:
                user.current_plan_id = plan.id
                user.subscription_status = "active"
                user.auto_renew = True
                
                days = 365 if invoice.billing_cycle == "yearly" else 30
                user.subscription_expires_at = datetime.now(timezone.utc) + timedelta(days=days)
                
                user.tokens_balance += plan.tokens_per_month
                user.tokens_total_earned += plan.tokens_per_month
        
        await db.commit()
    
    elif event_type == "payment_intent.payment_failed":
        invoice.status = InvoiceStatus.FAILED
        invoice.payment_data = payment_intent
        await db.commit()
    
    return {"status": "ok"}


# Admin endpoints
@router.get("/admin/invoices", response_model=PaginatedResponse)
async def admin_list_invoices(
    page: int = 1,
    page_size: int = 50,
    status: Optional[str] = None,
    current_user: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """List all invoices (admin only)."""
    from sqlalchemy import func
    
    query = select(Invoice).order_by(Invoice.created_at.desc())
    if status:
        query = query.where(Invoice.status == status)
    
    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar()
    
    offset = (page - 1) * page_size
    result = await db.execute(query.offset(offset).limit(page_size))
    items = result.scalars().all()
    
    return PaginatedResponse(
        items=[InvoiceResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size
    )