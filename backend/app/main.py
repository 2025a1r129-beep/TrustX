"""TRUSTX AI FastAPI application entrypoint."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded

from app.config import get_settings
from app.database import Base, SessionLocal, engine
from app.routers import auth, intelligence, investigations, reviews
from app.security import limiter
from app.services.demo_seed import seed_demo_environment

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        if settings.enable_demo_mode:
            try:
                seed_demo_environment(db)
            except Exception as exc:
                logger.warning("Initial demo seed skipped/failed: %s", exc)
    yield


app = FastAPI(
    title="TRUSTX AI — Fake Review & Fraud Network Intelligence API",
    version="1.0.0",
    description=(
        "Multi-signal fake review detection, Review Mafia NetworkX clustering, "
        "Burst Intelligence, Explainable Trust Engine, and Evidence-Grounded AI Fraud Investigator."
    ),
    lifespan=lifespan,
)

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none';"
    return response


@app.exception_handler(Exception)
async def safe_global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled error on %s: %s", request.url.path, exc)
    return JSONResponse(status_code=500, content={"detail": "An unexpected internal error occurred."})


app.include_router(auth.router)
app.include_router(reviews.router)
app.include_router(intelligence.router)
app.include_router(investigations.router)


@app.get("/api/health", tags=["Health"])
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name}
