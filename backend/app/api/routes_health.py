"""Health checks (/health/live, /health/ready) and Prometheus /metrics endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Response, status
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text

from app.core.cache import get_sync_redis
from app.db.session import AsyncSessionLocal

router = APIRouter(tags=["observability"])


@router.get("/health/live")
async def liveness() -> dict[str, str]:
    """Return 200 OK when the API process event loop is alive."""
    return {"status": "alive"}


@router.get("/health/ready")
async def readiness(response: Response) -> dict[str, str]:
    """Verify PostgreSQL and Redis connectivity before serving traffic."""
    db_status = "ok"
    redis_status = "ok"

    try:
        async with AsyncSessionLocal() as session:
            await session.execute(text("SELECT 1"))
    except Exception:
        db_status = "error"

    try:
        get_sync_redis().ping()
    except Exception:
        redis_status = "error"

    ready = db_status == "ok" and redis_status == "ok"
    if not ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return {
        "status": "ready" if ready else "degraded",
        "database": db_status,
        "redis": redis_status,
    }


@router.get("/metrics")
async def prometheus_metrics() -> Response:
    """Expose Prometheus scrape metrics."""
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
