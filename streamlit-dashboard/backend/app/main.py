from __future__ import annotations
import asyncio
import sys
from pathlib import Path

# Ensure project root is on path so we can import utils from the main repo
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routes import insights, transactions, upload, reports, auth, nlp, ml, scheduler
from . import db as _db
from . import models as _models
from . import websocket as _ws
from .redis_publisher import start_publisher

app = FastAPI(title="Lumen Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(insights.router,      prefix="/insights",     tags=["insights"])
app.include_router(transactions.router,  prefix="/transactions",  tags=["transactions"])
app.include_router(upload.router,        prefix="/upload",        tags=["upload"])
app.include_router(reports.router,       prefix="/reports",       tags=["reports"])
app.include_router(auth.router,          prefix="/auth",          tags=["auth"])
app.include_router(nlp.router,           prefix="/nlp",           tags=["nlp"])
app.include_router(ml.router,            prefix="/ml",            tags=["ml"])
app.include_router(scheduler.router,     prefix="/schedule",      tags=["scheduler"])
app.include_router(_ws.router,           prefix="/ws",            tags=["websocket"])


@app.on_event("startup")
async def on_startup():
    # Ensure DB tables exist (useful for sqlite dev or first-run)
    try:
        _models.Base.metadata.create_all(bind=_db.engine)
    except Exception:
        pass

    # Launch real-time transaction publisher as a background task.
    # It publishes to Redis Pub/Sub (or falls back to an in-process queue
    # when Redis is not available) every 2 seconds.
    asyncio.create_task(start_publisher(interval=2.0))


@app.get("/health")
def health():
    return {"status": "ok"}
