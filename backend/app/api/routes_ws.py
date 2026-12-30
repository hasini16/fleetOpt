"""WebSocket endpoint bridging Redis Pub/Sub solver progress to clients."""

from __future__ import annotations

import asyncio
import json

import redis.asyncio as aioredis
from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.config import get_settings
from app.core.cache import run_channel

router = APIRouter(tags=["websocket"])

_TERMINAL_STAGES = {"SUCCEEDED", "INFEASIBLE", "FAILED", "CANCELLED"}


@router.websocket("/api/v1/ws/runs/{run_id}")
async def stream_run_progress(websocket: WebSocket, run_id: str) -> None:
    """Stream real-time solver state transitions and incumbent cost updates."""
    await websocket.accept()
    redis_client = aioredis.from_url(get_settings().redis_url, decode_responses=True)
    pubsub = redis_client.pubsub()
    await pubsub.subscribe(run_channel(run_id))

    try:
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            if message and message.get("type") == "message":
                data_str = str(message["data"])
                await websocket.send_text(data_str)
                try:
                    parsed = json.loads(data_str)
                    if parsed.get("stage") in _TERMINAL_STAGES:
                        break
                except json.JSONDecodeError:
                    continue
            else:
                await asyncio.sleep(0.15)
    except WebSocketDisconnect:
        return
    finally:
        await pubsub.unsubscribe(run_channel(run_id))
        await pubsub.aclose()
        await redis_client.aclose()
