import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.cache import redis_client
from app.database import engine

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:  # noqa: ARG001
    """Startup/shutdown lifecycle for the FastAPI app.

    Using lifespan instead of on_event decorators — on_event is deprecated
    in modern FastAPI.  The async context manager pattern lets us cleanly
    acquire resources on startup and release them on shutdown.
    """
    logger.info("Starting up — connecting to database and cache")
    yield
    logger.info("Shutting down — closing connections")
    await engine.dispose()
    await redis_client.aclose()


app = FastAPI(
    title="HoopMetrics",
    description="NBA analytics API — player stats, team matchups, leaderboards",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS: frontend will live on a different origin (Vercel).
# In dev we allow all origins; in prod this gets locked to the real domain.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["GET"],
    allow_headers=["*"],
)


@app.get("/health")
async def health_check() -> dict[str, Any]:
    """Liveness check for ECS target groups and local dev.

    Verifies both the DB connection pool and Redis are reachable.
    Returns 200 even if Redis is down (degraded but functional).
    """
    status: dict[str, Any] = {"status": "healthy"}

    # DB check — borrow a connection from the pool
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        status["database"] = "connected"
    except Exception:
        status["database"] = "disconnected"
        status["status"] = "degraded"

    # Redis check
    try:
        await redis_client.ping()
        status["cache"] = "connected"
    except Exception:
        status["cache"] = "disconnected"

    return status
