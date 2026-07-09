"""
websocket.py
============
FastAPI WebSocket endpoint for real-time transaction streaming.

Endpoint
--------
    ws://<host>/ws/transactions

Behaviour
---------
* Subscribes to the Redis Pub/Sub channel ``live_transactions``.
* Forwards every published JSON message to the connected WebSocket client.
* Falls back to the in-process ``fallback_queue`` (from redis_publisher)
  when Redis is not reachable — clients always receive live data.
* Sends a ``ping`` frame every 30 s to keep the connection alive through
  proxies / load balancers.
* Disconnects cleanly on client close or network errors.

Authentication
--------------
Pass a bearer token via query-param or header if needed.
Currently open for demo purposes (mirrors the existing CORS policy).
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from .redis_publisher import fallback_queue

log = logging.getLogger("lumen.websocket")

router = APIRouter()

PING_INTERVAL = 30   # seconds between keep-alive pings
CHANNEL = "live_transactions"


class _ConnectionManager:
    """Tracks all active WebSocket connections (for future broadcast use)."""

    def __init__(self) -> None:
        self._active: list[WebSocket] = []

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self._active.append(ws)
        log.info("WS client connected  — total active: %d", len(self._active))

    def disconnect(self, ws: WebSocket) -> None:
        if ws in self._active:
            self._active.remove(ws)
            log.info("WS client disconnected — total active: %d", len(self._active))

    async def broadcast(self, message: str) -> None:
        """Send *message* to every active client (best-effort)."""
        dead: list[WebSocket] = []
        for ws in list(self._active):
            try:
                await ws.send_text(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._active.remove(ws)


manager = _ConnectionManager()


async def _stream_from_redis(ws: WebSocket) -> None:
    """Subscribe to Redis and forward messages to *ws* until disconnect."""
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    import redis.asyncio as aioredis

    r = aioredis.from_url(
        redis_url,
        socket_connect_timeout=2,
        socket_timeout=2,
        decode_responses=True,
    )
    pubsub = r.pubsub()
    await pubsub.subscribe(CHANNEL)
    log.info("WS handler subscribed to Redis channel '%s'", CHANNEL)

    try:
        ping_task = asyncio.create_task(_ping_loop(ws))
        async for message in pubsub.listen():
            if message["type"] == "message":
                await ws.send_text(message["data"])
    finally:
        ping_task.cancel()
        await pubsub.unsubscribe(CHANNEL)
        await r.aclose()


async def _stream_from_fallback(ws: WebSocket) -> None:
    """Read from the in-process queue and forward messages to *ws*."""
    log.info("WS handler using in-process fallback queue")
    ping_task = asyncio.create_task(_ping_loop(ws))
    try:
        while True:
            payload = await fallback_queue.get()
            await ws.send_text(payload)
            # Put the message back so other concurrent connections also see it
            # (Simple fan-out: each client gets its own copy via the loop.)
            # Note: for true fan-out with multiple clients use manager.broadcast.
    finally:
        ping_task.cancel()


async def _ping_loop(ws: WebSocket) -> None:
    """Send a JSON ping frame every PING_INTERVAL seconds."""
    while True:
        await asyncio.sleep(PING_INTERVAL)
        try:
            await ws.send_text(json.dumps({"type": "ping"}))
        except Exception:
            break


@router.websocket("/transactions")
async def ws_transactions(websocket: WebSocket) -> None:
    """
    WebSocket endpoint — streams live transaction events.

    Each message is a JSON object with the following shape::

        {
            "id": 10042,
            "timestamp": "2026-05-05T14:30:00Z",
            "date": "2026-05-05",
            "region": "APAC",
            "product": "Atlas Cloud",
            "category": "Software",
            "customer_segment": "Enterprise",
            "units": 7,
            "revenue": 13440,
            "cost": 6048,
            "profit": 7392,
            "source": "live"
        }

    Keep-alive pings are sent every 30 s::

        {"type": "ping"}
    """
    await manager.connect(websocket)
    try:
        # ── try Redis first ──────────────────────────────────────────────────
        redis_ok = False
        try:
            redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
            import redis.asyncio as aioredis
            probe = aioredis.from_url(redis_url, socket_connect_timeout=1)
            await probe.ping()
            await probe.aclose()
            redis_ok = True
        except Exception:
            log.info("Redis probe failed — using fallback queue for this client")

        if redis_ok:
            await _stream_from_redis(websocket)
        else:
            await _stream_from_fallback(websocket)

    except WebSocketDisconnect:
        log.info("Client sent disconnect frame")
    except Exception as exc:
        log.warning("WS error: %s", exc)
    finally:
        manager.disconnect(websocket)
