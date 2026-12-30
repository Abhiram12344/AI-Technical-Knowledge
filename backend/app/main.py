import logging
import time
import uuid
from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from app.core.config import settings
from app.core.traffic import rate_limiter, telemetry
from app.database.database import engine, Base, init_db_migrations, check_database_health, get_pool_status
from app.rag.embeddings import embedding_service
from app.rag.vector_store import get_vector_cache_stats
from app.rag.load_balancer import gemini_balancer, ollama_balancer, ai_fair_queue
from app.api import auth, documents, chat, ai, evaluation, dashboard

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger("app")

# Validate production environment before startup
settings.validate_production_settings()

# Initialize database tables and idempotent column migrations (SQLite & PostgreSQL)
Base.metadata.create_all(bind=engine)
init_db_migrations()

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="High-concurrency Production RAG Technical Document Assistant powered by FastAPI, PostgreSQL/SQLite, FAISS, PyMuPDF, Ollama, and Google Gemini.",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=None if settings.is_production else f"{settings.API_V1_STR}/docs",
    redoc_url=None if settings.is_production else f"{settings.API_V1_STR}/redoc",
)

# GZip compression cuts JSON payload bandwidth ~60-75% under heavy traffic
app.add_middleware(GZipMiddleware, minimum_size=1024)

# Build dynamic allowed origins list
cors_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:8080",
]
if settings.FRONTEND_URL and settings.FRONTEND_URL.strip() != "*":
    cleaned_frontend = settings.FRONTEND_URL.strip().rstrip("/")
    if cleaned_frontend and cleaned_frontend not in cors_origins:
        cors_origins.append(cleaned_frontend)
if settings.ALLOWED_ORIGINS:
    for origin in settings.ALLOWED_ORIGINS.split(","):
        cleaned = origin.strip().rstrip("/")
        if cleaned and cleaned != "*" and cleaned not in cors_origins:
            cors_origins.append(cleaned)

# Enable CORS for local React development and production deployments (Vercel, custom domains)
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_origin_regex=r"^(https?://(localhost|127\.0\.0\.1)(:\d+)?|https://.*\.vercel\.app)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client and request.client.host else "unknown"


# Traffic protection, observability, and security headers middleware
@app.middleware("http")
async def traffic_and_security_middleware(request: Request, call_next):
    request_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:16]
    path = request.url.path
    start = time.perf_counter()

    # Exempt health/metrics probes from rate limiting so load balancers never get throttled
    is_probe = path in ("/", "/health", f"{settings.API_V1_STR}/health", "/metrics", f"{settings.API_V1_STR}/metrics")

    rate_limit_remaining = None
    rate_limit_cap = None

    if settings.RATE_LIMIT_ENABLED and not is_probe and request.method != "OPTIONS":
        client_ip = _client_ip(request)
        if path.startswith(f"{settings.API_V1_STR}/auth/login") or path.startswith(f"{settings.API_V1_STR}/auth/register") or path.startswith(f"{settings.API_V1_STR}/auth/forgot-password"):
            rate_limit_cap = settings.RATE_LIMIT_AUTH_PER_MINUTE
            bucket_key = f"auth:{client_ip}"
        elif path.startswith(f"{settings.API_V1_STR}/chat/ask"):
            rate_limit_cap = settings.RATE_LIMIT_CHAT_PER_MINUTE
            bucket_key = f"chat:{client_ip}"
        else:
            rate_limit_cap = settings.RATE_LIMIT_REQUESTS_PER_MINUTE
            bucket_key = f"global:{client_ip}"

        allowed, remaining, retry_after = rate_limiter.allow(bucket_key, rate_limit_cap)
        rate_limit_remaining = remaining
        if not allowed:
            telemetry.record_rate_limited()
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={"detail": "Too many requests. Please slow down and try again shortly."},
                headers={
                    "Retry-After": str(retry_after),
                    "X-RateLimit-Limit": str(rate_limit_cap),
                    "X-RateLimit-Remaining": "0",
                    "X-Request-ID": request_id,
                },
            )

    # Graceful load shedding when in-flight concurrency saturates worker capacity
    if not is_probe and not telemetry.enter_request():
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Server is currently experiencing heavy traffic. Please retry in a moment."},
            headers={
                "Retry-After": "2",
                "X-Request-ID": request_id,
            },
        )

    entered_counter = not is_probe
    try:
        response = await call_next(request)
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        if entered_counter:
            telemetry.record_response(response.status_code, latency_ms)

        response.headers.setdefault("X-Request-ID", request_id)
        response.headers.setdefault("X-Process-Time-Ms", str(latency_ms))
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        if rate_limit_cap is not None and rate_limit_remaining is not None:
            response.headers.setdefault("X-RateLimit-Limit", str(rate_limit_cap))
            response.headers.setdefault("X-RateLimit-Remaining", str(rate_limit_remaining))
        if settings.is_production:
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains"
            )
        return response
    except Exception:
        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        if entered_counter:
            telemetry.record_response(500, latency_ms)
        raise


# Global Exception Handler to ensure no raw stack traces are leaked to clients
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled server error on {request.url}: {exc}")
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={"detail": "An internal server error occurred. Please try again later."}
    )


# Include API Routers
app.include_router(auth.router, prefix=settings.API_V1_STR)
app.include_router(documents.router, prefix=settings.API_V1_STR)
app.include_router(chat.router, prefix=settings.API_V1_STR)
app.include_router(ai.router, prefix=settings.API_V1_STR)
app.include_router(evaluation.router, prefix=settings.API_V1_STR)
app.include_router(dashboard.router, prefix=settings.API_V1_STR)


def _build_health_response():
    db_health = check_database_health()
    payload = {
        "status": "healthy" if db_health["connected"] else "degraded",
        "project": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "database": db_health,
    }
    status_code = status.HTTP_200_OK if db_health["connected"] else status.HTTP_503_SERVICE_UNAVAILABLE
    return JSONResponse(status_code=status_code, content=payload)


def _build_metrics_response():
    if not settings.ENABLE_METRICS_ENDPOINT:
        return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": "Metrics disabled."})
    return {
        "service": settings.PROJECT_NAME,
        "environment": settings.ENVIRONMENT,
        "traffic": telemetry.snapshot(),
        "database_pool": get_pool_status(),
        "caches": {
            "embedding_query_cache": embedding_service.get_cache_stats(),
            "vector_store_cache": get_vector_cache_stats(),
        },
        "ai_load_balancer": {
            "strategy": settings.LLM_LB_STRATEGY,
            "fair_queue": ai_fair_queue.stats(),
            "gemini_pool": gemini_balancer.stats(),
            "ollama_pool": ollama_balancer.stats(),
        },
        "limits": {
            "rate_limit_enabled": settings.RATE_LIMIT_ENABLED,
            "global_rpm": settings.RATE_LIMIT_REQUESTS_PER_MINUTE,
            "auth_rpm": settings.RATE_LIMIT_AUTH_PER_MINUTE,
            "chat_rpm": settings.RATE_LIMIT_CHAT_PER_MINUTE,
            "max_concurrent_requests": settings.MAX_CONCURRENT_REQUESTS,
        },
    }


@app.get("/health")
def health_check():
    return _build_health_response()


@app.get(f"{settings.API_V1_STR}/health")
def api_health_check():
    return _build_health_response()


@app.get("/metrics")
def metrics():
    return _build_metrics_response()


@app.get(f"{settings.API_V1_STR}/metrics")
def api_metrics():
    return _build_metrics_response()


@app.get("/")
def root():
    return {
        "message": f"Welcome to {settings.PROJECT_NAME} API",
        "environment": settings.ENVIRONMENT,
        "health": "/health",
        "metrics": "/api/metrics",
    }
