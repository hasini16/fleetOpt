"""Redis cache and Pub/Sub bridge for real-time solver progress streaming."""

from __future__ import annotations

import json
import logging
from typing import Any

import redis

from app.config import get_settings

logger = logging.getLogger(__name__)


def run_channel(run_id: str) -> str:
    """Return Redis Pub/Sub channel name for a given optimization run."""
    return f"fleetopt:runs:{run_id}:events"


def get_sync_redis() -> redis.Redis:
    """Create a synchronous Redis client for Celery workers and caching."""
    return redis.Redis.from_url(get_settings().redis_url, decode_responses=True)


def publish_run_event(run_id: str, payload: dict[str, Any]) -> None:
    """Publish a JSON solver event to Redis Pub/Sub without failing the solve."""
    try:
        client = get_sync_redis()
        client.publish(run_channel(run_id), json.dumps(payload, default=str))
    except Exception as exc:
        logger.warning(
            "Failed to publish progress event to Redis",
            extra={"run_id": run_id, "event": str(exc)},
        )
