"""FastAPI application entry point."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from sqlalchemy import text

from app.config import settings
from app.database import engine, init_db, close_db, check_db_connection
from app.auth.router import router as auth_router
from app.plans.router import router as plans_router
from app.blog.router import router as blog_router
from app.dashboard.router import router as dashboard_router


# Rate limiter
limiter = Limiter(
    key_func=get_remote_address,
    default_limits=[settings.RATE_LIMIT_DEFAULT] if settings.RATE_LIMIT_ENABLED else [],
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    if settings.DEBUG:
        await init_db()

    yield

    # Shutdown
    await close_db()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Unified API for accessing multiple LLM providers",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
    lifespan=lifespan,
)

# Rate limiter state
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=settings.CORS_ALLOW_METHODS,
    allow_headers=settings.CORS_ALLOW_HEADERS,
)


# Custom exception handlers
@app.exception_handler(404)
async def not_found_handler(request: Request, exc):
    return JSONResponse(
        status_code=404,
        content={"detail": "Not found", "path": str(request.url)},
    )


@app.exception_handler(500)
async def internal_error_handler(request: Request, exc):
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


# Health check
@app.get(
    "/health",
    tags=["health"],
    summary="Health check endpoint",
)
@limiter.exempt
async def health_check(request: Request):
    """Health check for load balancers and monitoring."""
    db_healthy = await check_db_connection()

    return {
        "status": "healthy" if db_healthy else "degraded",
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "database": "connected" if db_healthy else "disconnected",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# Detailed health check (protected)
@app.get(
    "/health/detailed",
    tags=["health"],
    summary="Detailed health check",
)
@limiter.exempt
async def detailed_health_check(request: Request):
    """Detailed health check with dependency status."""
    # Check database
    db_healthy = False
    db_latency = 0
    try:
        import time
        start = time.perf_counter()
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        db_latency = int((time.perf_counter() - start) * 1000)
        db_healthy = True
    except Exception:
        pass

    # Check Redis
    redis_healthy = False
    redis_latency = 0
    try:
        import redis.asyncio as redis
        start = time.perf_counter()
        r = redis.from_url(settings.REDIS_URL)
        await r.ping()
        redis_latency = int((time.perf_counter() - start) * 1000)
        redis_healthy = True
    except Exception:
        pass

    return {
        "status": "healthy" if (db_healthy and redis_healthy) else "degraded",
        "version": settings.APP_VERSION,
        "environment": settings.ENVIRONMENT,
        "dependencies": {
            "database": {
                "status": "healthy" if db_healthy else "unhealthy",
                "latency_ms": db_latency,
            },
            "redis": {
                "status": "healthy" if redis_healthy else "unhealthy",
                "latency_ms": redis_latency,
            },
        },
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


# Include routers
app.include_router(auth_router, prefix="/api/v1")
app.include_router(plans_router, prefix="/api/v1")
app.include_router(blog_router, prefix="/api/v1")
app.include_router(dashboard_router, prefix="/api/v1")


# Root endpoint
@app.get("/", tags=["root"])
async def root():
    """Root endpoint with API info."""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "docs": "/docs" if settings.DEBUG else "disabled",
        "health": "/health",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        workers=settings.WORKERS,
    )