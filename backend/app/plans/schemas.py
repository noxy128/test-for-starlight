from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class CheckoutSessionCreate(BaseModel):
    plan_id: int
    billing_cycle: str = "monthly"  # monthly, yearly
    success_url: Optional[str] = None
    cancel_url: Optional[str] = None


class CheckoutSessionResponse(BaseModel):
    session_id: str
    url: str


class PaymentWebhook(BaseModel):
    event_type: str
    session_id: str
    user_id: Optional[int] = None
    plan_id: Optional[int] = None
    metadata: dict = {}