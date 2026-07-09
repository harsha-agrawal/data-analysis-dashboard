"""
redis_publisher.py
==================
Background async publisher that synthesises a realistic transaction every
2 seconds and publishes it to the Redis channel ``live_transactions``.

Design goals
------------
* Runs as a FastAPI startup background task (asyncio.create_task).
* Publishes JSON-encoded transaction dicts to Redis Pub/Sub.
* Falls back gracefully when Redis is unavailable — stores events in a
  small in-process asyncio.Queue so the WebSocket endpoint can still
  stream data (no crash, no blocking).
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import random
import time
from datetime import datetime
from typing import Optional

log = logging.getLogger("lumen.publisher")

# ── shared in-process fallback queue ────────────────────────────────────────
# When Redis is not available the publisher enqueues events here and the
# WebSocket handler reads from this queue instead of a Redis subscription.
fallback_queue: asyncio.Queue[str] = asyncio.Queue(maxsize=200)

# ── sample data pools (mirrors data_loader.py) ──────────────────────────────
_REGIONS = [
    "Mumbai, Maharashtra", "Bengaluru, Karnataka", "Chennai, Tamil Nadu", "Ahmedabad, Gujarat", "New Delhi, Delhi", 
    "Kolkata, West Bengal", "Lucknow, Uttar Pradesh", "Hyderabad, Telangana", "Jaipur, Rajasthan", "Amritsar, Punjab", 
    "Kochi, Kerala", "Bhopal, Madhya Pradesh"
]
_PRODUCTS = [
    ("Reliance Industries", "Energy", 2500),
    ("TCS", "Technology", 3800),
    ("HDFC Bank", "Finance", 1600),
    ("Infosys", "Technology", 1450),
    ("ICICI Bank", "Finance", 1100),
    ("SBI", "Finance", 800),
    ("Bharti Airtel", "Telecom", 1300),
    ("ITC Limited", "FMCG", 430),
    ("L&T", "Engineering", 3500),
    ("HUL", "FMCG", 2400),
]
_SEGMENTS = ["Enterprise", "Mid-Market", "SMB"]
_SEG_MULT = {"Enterprise": 1.6, "Mid-Market": 1.0, "SMB": 0.55}
_REG_MULT = {
    "Mumbai, Maharashtra": 1.4,
    "Bengaluru, Karnataka": 1.3,
    "Chennai, Tamil Nadu": 1.25,
    "Ahmedabad, Gujarat": 1.2,
    "New Delhi, Delhi": 1.5,
    "Kolkata, West Bengal": 1.0,
    "Lucknow, Uttar Pradesh": 1.1,
    "Hyderabad, Telangana": 1.2,
    "Jaipur, Rajasthan": 0.85,
    "Amritsar, Punjab": 1.3,
    "Kochi, Kerala": 1.1,
    "Bhopal, Madhya Pradesh": 0.9,
}

_tx_counter: int = 10_000  # start IDs above the static dataset


def _make_transaction() -> dict:
    """Generate one synthetic transaction dict."""
    global _tx_counter
    _tx_counter += 1

    region = random.choice(_REGIONS)
    product, category, base_price = random.choice(_PRODUCTS)
    segment = random.choice(_SEGMENTS)

    units   = max(1, int((1 + random.random() * 12) * _REG_MULT[region]))
    noise   = 0.85 + random.random() * 0.4
    revenue = int(units * base_price * noise * _SEG_MULT[segment])
    cost    = int(revenue * (0.45 + random.random() * 0.15))

    return {
        "id":               _tx_counter,
        "timestamp":        datetime.utcnow().isoformat() + "Z",
        "date":             datetime.utcnow().strftime("%Y-%m-%d"),
        "region":           region,
        "product":          product,
        "category":         category,
        "customer_segment": segment,
        "units":            units,
        "revenue":          revenue,
        "cost":             cost,
        "profit":           revenue - cost,
        "source":           "live",
    }


async def start_publisher(interval: float = 2.0) -> None:
    """
    Entry point called by main.py on startup.

    Tries to connect to Redis. If Redis is reachable, publishes to the
    ``live_transactions`` channel every *interval* seconds.
    If Redis is not available, pushes the same events into
    ``fallback_queue`` so the WebSocket endpoint can still serve clients.
    """
    redis_client: Optional[object] = None

    # ── attempt Redis connection ─────────────────────────────────────────────
    redis_url = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
    try:
        import redis.asyncio as aioredis  # redis>=4.2 ships async client

        redis_client = aioredis.from_url(
            redis_url,
            socket_connect_timeout=2,
            socket_timeout=2,
            decode_responses=True,
        )
        await redis_client.ping()
        log.info(f"✅ Redis connected to {redis_url} — publishing to 'live_transactions'")
    except Exception as exc:
        log.warning(
            f"⚠️  Redis unavailable at {redis_url} (%s). "
            "Falling back to in-process queue for WebSocket delivery.", exc
        )
        redis_client = None

    # ── publish loop ─────────────────────────────────────────────────────────
    while True:
        tx      = _make_transaction()
        payload = json.dumps(tx)

        if redis_client is not None:
            try:
                await redis_client.publish("live_transactions", payload)
            except Exception as exc:
                log.warning("Redis publish error: %s — switching to fallback", exc)
                redis_client = None

        # Always push to fallback queue too so non-Redis WS handler works
        if redis_client is None:
            if fallback_queue.full():
                # Drop oldest event to make room
                try:
                    fallback_queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            await fallback_queue.put(payload)

        await asyncio.sleep(interval)
