"""Vaya Voice Pipeline — FastAPI Application."""

import structlog
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import make_asgi_app

from app.config import settings

logger = structlog.get_logger()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown."""
    logger.info("vaya_voice_pipeline_starting", port=settings.port)
    # Initialize connections
    yield
    logger.info("vaya_voice_pipeline_stopping")


app = FastAPI(
    title="Vaya Voice Pipeline",
    description="AI Voice Operations Platform — Streaming Voice Processing",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Prometheus metrics
metrics_app = make_asgi_app()
app.mount("/metrics", metrics_app)


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "vaya-voice-pipeline", "version": "0.1.0"}


# Import and register routers
from app.api import calls, sessions, webhooks, onboarding  # noqa: E402

app.include_router(calls.router, prefix="/api/v1", tags=["calls"])
app.include_router(sessions.router, prefix="/api/v1", tags=["sessions"])
app.include_router(webhooks.router, prefix="/api/v1", tags=["webhooks"])
app.include_router(onboarding.router, prefix="/api/v1", tags=["onboarding"])
