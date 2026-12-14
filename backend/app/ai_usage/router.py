from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import selectinload
from app.database import get_db
from app.auth.models import User, UsageLog, Model
from app.auth.dependencies import get_current_active_user, get_current_admin
from app.auth.schemas import PaginatedResponse
from pydantic import BaseModel, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone


router = APIRouter(prefix="/ai", tags=["ai"])


# Schemas
class ModelResponse(BaseModel):
    id: int
    slug: str
    name: str
    display_name: str
    description: Optional[str]
    type: str
    provider: str
    input_price_per_1k: int
    output_price_per_1k: int
    image_price: Optional[int]
    video_price_per_sec: Optional[int]
    audio_price_per_sec: Optional[int]
    context_window: int
    max_output_tokens: int
    supports_streaming: bool
    supports_images: bool
    supports_video: bool
    supports_audio: bool
    is_active: bool
    is_featured: bool
    sort_order: int
    
    model_config = ConfigDict(from_attributes=True)


class ChatRequest(BaseModel):
    model: str
    messages: List[Dict[str, Any]]
    temperature: Optional[float] = 0.7
    max_tokens: Optional[int] = None
    stream: bool = False


class ChatResponse(BaseModel):
    id: str
    model: str
    choices: List[Dict[str, Any]]
    usage: Dict[str, int]
    created: int


class UsageLogResponse(BaseModel):
    id: int
    model_slug: str
    model_name: str
    request_type: str
    tokens_input: int
    tokens_output: int
    images_count: int
    video_seconds: int
    audio_seconds: int
    cost_tokens: int
    status: str
    created_at: datetime
    
    model_config = ConfigDict(from_attributes=True)


# Model catalog
@router.get("/models", response_model=List[ModelResponse])
async def list_models(
    type: Optional[str] = None,
    provider: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """List available AI models."""
    query = select(Model).where(Model.is_active == True)
    
    if type:
        query = query.where(Model.type == type)
    if provider:
        query = query.where(Model.provider == provider)
    
    query = query.order_by(Model.sort_order, Model.display_name)
    result = await db.execute(query)
    return result.scalars().all()


@router.get("/models/{model_slug}", response_model=ModelResponse)
async def get_model(
    model_slug: str,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get model details."""
    result = await db.execute(select(Model).where(Model.slug == model_slug, Model.is_active == True))
    model = result.scalar_one_or_none()
    
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    return model


# Chat completion (stub - integrate with actual providers)
@router.post("/chat", response_model=ChatResponse)
async def chat_completion(
    request: ChatRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Chat completion endpoint."""
    # Find model
    result = await db.execute(select(Model).where(Model.slug == request.model, Model.is_active == True))
    model = result.scalar_one_or_none()
    
    if not model:
        raise HTTPException(status_code=404, detail="Model not found")
    
    # Check user has enough tokens
    # Estimate tokens (rough: ~4 chars per token for input, response varies)
    input_text = " ".join([m.get("content", "") for m in request.messages if m.get("content")])
    estimated_input_tokens = len(input_text) // 4
    estimated_output_tokens = request.max_tokens or 1000
    estimated_cost = estimated_input_tokens * model.input_price_per_1k // 1000 + estimated_output_tokens * model.output_price_per_1k // 1000
    
    if current_user.tokens_balance < estimated_cost:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Insufficient tokens. Need ~{estimated_cost}, have {current_user.tokens_balance}"
        )
    
    # In production: call actual AI provider API
    # For now, return mock response
    import uuid
    import time
    
    actual_output = "This is a mock response. Integrate with OpenAI/Anthropic/local models in production."
    actual_output_tokens = len(actual_output) // 4
    actual_input_tokens = estimated_input_tokens
    actual_cost = actual_input_tokens * model.input_price_per_1k // 1000 + actual_output_tokens * model.output_price_per_1k // 1000
    
    # Deduct tokens
    current_user.tokens_balance -= actual_cost
    current_user.tokens_total_spent += actual_cost
    
    # Log usage
    usage_log = UsageLog(
        user_id=current_user.id,
        model_slug=model.slug,
        model_name=model.display_name,
        request_type="chat",
        tokens_input=actual_input_tokens,
        tokens_output=actual_output_tokens,
        images_count=0,
        video_seconds=0,
        audio_seconds=0,
        cost_tokens=actual_cost,
        status="success",
        request_data={"model": request.model, "messages_count": len(request.messages)},
        response_data={"choices": 1}
    )
    db.add(usage_log)
    await db.commit()
    
    return ChatResponse(
        id=f"chatcmpl-{uuid.uuid4().hex[:24]}",
        model=model.slug,
        choices=[{
            "index": 0,
            "message": {"role": "assistant", "content": actual_output},
            "finish_reason": "stop"
        }],
        usage={
            "prompt_tokens": actual_input_tokens,
            "completion_tokens": actual_output_tokens,
            "total_tokens": actual_input_tokens + actual_output_tokens
        },
        created=int(time.time())
    )


# Image generation (stub)
class ImageRequest(BaseModel):
    model: str
    prompt: str
    n: int = 1
    size: str = "1024x1024"
    quality: str = "standard"


class ImageResponse(BaseModel):
    id: str
    created: int
    data: List[Dict[str, str]]


@router.post("/images", response_model=ImageResponse)
async def generate_images(
    request: ImageRequest,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Generate images."""
    result = await db.execute(select(Model).where(Model.slug == request.model, Model.is_active == True, Model.supports_images == True))
    model = result.scalar_one_or_none()
    
    if not model:
        raise HTTPException(status_code=404, detail="Model not found or doesn't support images")
    
    estimated_cost = request.n * (model.image_price or 5000)  # Default 5000 tokens per image
    
    if current_user.tokens_balance < estimated_cost:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail=f"Insufficient tokens. Need ~{estimated_cost}, have {current_user.tokens_balance}"
        )
    
    # Mock response
    import uuid, time
    
    current_user.tokens_balance -= estimated_cost
    current_user.tokens_total_spent += estimated_cost
    
    usage_log = UsageLog(
        user_id=current_user.id,
        model_slug=model.slug,
        model_name=model.display_name,
        request_type="image",
        tokens_input=0,
        tokens_output=0,
        images_count=request.n,
        video_seconds=0,
        audio_seconds=0,
        cost_tokens=estimated_cost,
        status="success",
        request_data={"prompt": request.prompt, "n": request.n, "size": request.size},
        response_data={"images": request.n}
    )
    db.add(usage_log)
    await db.commit()
    
    return ImageResponse(
        id=f"img-{uuid.uuid4().hex[:16]}",
        created=int(time.time()),
        data=[{"url": f"https://placeholder.com/{request.size}.png", "revised_prompt": request.prompt} for _ in range(request.n)]
    )


# Usage history
@router.get("/usage", response_model=PaginatedResponse)
async def get_usage(
    page: int = 1,
    page_size: int = 20,
    model_slug: Optional[str] = None,
    request_type: Optional[str] = None,
    current_user: User = Depends(get_current_active_user),
    db: AsyncSession = Depends(get_db)
):
    """Get usage logs."""
    query = select(UsageLog).where(UsageLog.user_id == current_user.id)
    
    if model_slug:
        query = query.where(UsageLog.model_slug == model_slug)
    if request_type:
        query = query.where(UsageLog.request_type == request_type)
    
    count_result = await db.execute(select(func.count()).select_from(query.subquery()))
    total = count_result.scalar()
    
    offset = (page - 1) * page_size
    result = await db.execute(
        query.order_by(UsageLog.created_at.desc()).offset(offset).limit(page_size)
    )
    items = result.scalars().all()
    
    return PaginatedResponse(
        items=[UsageLogResponse.model_validate(i) for i in items],
        total=total,
        page=page,
        page_size=page_size,
        total_pages=(total + page_size - 1) // page_size
    )


# Token balance
@router.get("/balance")
async def get_balance(
    current_user: User = Depends(get_current_active_user)
):
    """Get current token balance."""
    return {
        "balance": current_user.tokens_balance,
        "total_earned": current_user.tokens_total_earned,
        "total_spent": current_user.tokens_total_spent,
        "subscription_status": current_user.subscription_status,
        "plan_name": current_user.plan.name if current_user.plan else None
    }


# Admin: sync models from provider
@router.post("/admin/sync-models")
async def sync_models(
    current_user: User = Depends(get_current_admin),
    db: AsyncSession = Depends(get_db)
):
    """Sync models from providers (admin only)."""
    # In production: fetch from OpenAI, Anthropic, etc.
    # For now, create some defaults
    
    default_models = [
        {
            "slug": "gpt-4o",
            "name": "gpt-4o",
            "display_name": "GPT-4o",
            "description": "Most capable multimodal model",
            "type": "chat",
            "provider": "openai",
            "input_price_per_1k": 500,
            "output_price_per_1k": 1500,
            "context_window": 128000,
            "max_output_tokens": 4096,
            "supports_streaming": True,
            "supports_images": True,
            "is_featured": True,
            "sort_order": 1
        },
        {
            "slug": "gpt-4o-mini",
            "name": "gpt-4o-mini",
            "display_name": "GPT-4o mini",
            "description": "Fast and affordable",
            "type": "chat",
            "provider": "openai",
            "input_price_per_1k": 15,
            "output_price_per_1k": 60,
            "context_window": 128000,
            "max_output_tokens": 16384,
            "supports_streaming": True,
            "supports_images": True,
            "sort_order": 2
        },
        {
            "slug": "claude-3-5-sonnet",
            "name": "claude-3-5-sonnet-20241022",
            "display_name": "Claude 3.5 Sonnet",
            "description": "Anthropic's most intelligent model",
            "type": "chat",
            "provider": "anthropic",
            "input_price_per_1k": 300,
            "output_price_per_1k": 1500,
            "context_window": 200000,
            "max_output_tokens": 8192,
            "supports_streaming": True,
            "supports_images": True,
            "sort_order": 3
        },
        {
            "slug": "dall-e-3",
            "name": "dall-e-3",
            "display_name": "DALL·E 3",
            "description": "High quality image generation",
            "type": "image",
            "provider": "openai",
            "input_price_per_1k": 0,
            "output_price_per_1k": 0,
            "image_price": 4000,
            "context_window": 0,
            "max_output_tokens": 0,
            "supports_images": True,
            "sort_order": 10
        },
        {
            "slug": "gpt-4o-audio",
            "name": "gpt-4o-audio-preview",
            "display_name": "GPT-4o Audio",
            "description": "Audio input/output",
            "type": "audio",
            "provider": "openai",
            "input_price_per_1k": 1000,
            "output_price_per_1k": 2000,
            "audio_price_per_sec": 100,
            "context_window": 128000,
            "max_output_tokens": 4096,
            "supports_audio": True,
            "sort_order": 20
        }
    ]
    
    created = 0
    updated = 0
    
    for m in default_models:
        result = await db.execute(select(Model).where(Model.slug == m["slug"]))
        existing = result.scalar_one_or_none()
        
        if existing:
            for k, v in m.items():
                setattr(existing, k, v)
            existing.updated_at = datetime.now(timezone.utc)
            updated += 1
        else:
            model = Model(**m)
            db.add(model)
            created += 1
    
    await db.commit()
    
    return {"created": created, "updated": updated, "message": "Models synced"}