from __future__ import annotations
import os
from celery import Celery
from celery.schedules import crontab

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")

# --- Fallback for Redis ---
# If Redis is unavailable (common on local Windows setups), we fallback to 
# using the local sqlite DB as a broker so background tasks don't crash the stack.
broker_url = REDIS_URL
result_backend = REDIS_URL

try:
    import socket
    # Simple check for redis port 6379
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1)
    s.connect(("localhost", 6379))
    s.close()
except (socket.error, ConnectionRefusedError):
    # Redis down — use sqlite as fallback broker
    # Path relative to the root of the project
    db_path = os.path.join(os.getcwd(), "backend", "celery_broker.db")
    broker_url = f"sqla+sqlite:///{db_path}"
    result_backend = "db+sqlite:///backend/celery_results.db"

celery_app = Celery("backend", broker=broker_url, backend=result_backend)
celery_app.conf.broker_connection_retry_on_startup = True

celery_app.conf.task_routes = {"backend.app.tasks.*": {"queue": "default"}}

# Celery Beat Configuration
celery_app.conf.beat_schedule = {
    # Check for sales anomalies every hour
    "check-sales-alerts-hourly": {
        "task": "backend.app.tasks.check_sales_alerts",
        "schedule": crontab(minute=0), # Every hour on the dot
    },
    # Heartbeat for dynamic schedules (Checks DB for tasks to trigger)
    "process-dynamic-schedules-every-5-min": {
        "task": "backend.app.tasks.process_dynamic_schedules",
        "schedule": crontab(minute="*/5"),
    },
}

celery_app.conf.timezone = "UTC"

if __name__ == "__main__":
    celery_app.start()
