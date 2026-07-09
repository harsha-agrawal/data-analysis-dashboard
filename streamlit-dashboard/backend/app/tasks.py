from __future__ import annotations
import os
import uuid
from backend.celery_worker import celery_app
import pandas as pd
from backend.app.db import SessionLocal
from backend.app import crud
from utils.exports import build_pdf_report
from backend.app.utils.email_utils import send_email
from datetime import datetime, timedelta


@celery_app.task(name="backend.app.tasks.send_scheduled_email")
def send_scheduled_email(recipient: str, subject: str, body_html: str, report_id: str | None = None):
    attachment_path = None
    if report_id:
        attachment_path = os.path.join("backend/storage/reports", f"report-{report_id}.pdf")
    
    send_email(recipient, subject, body_html, attachment_path=attachment_path)


@celery_app.task(name="backend.app.tasks.check_sales_alerts")
def check_sales_alerts():
    """
    Check for sales anomalies (drop > 20% or spike).
    Compares last 24h to previous 24h.
    """
    db = SessionLocal()
    try:
        # Get active alert tasks from DB
        from backend.app.models import ScheduledTask
        alerts = db.query(ScheduledTask).filter(ScheduledTask.task_type == "sales_alert", ScheduledTask.is_active == True).all()
        if not alerts:
            return

        # Fetch recent data
        # In a real app, we'd query the DB with date filters.
        # For the demo, we'll use load_default_data and filter by 'date'
        from utils.data_loader import load_default_data
        df = load_default_data()
        
        today = datetime.now().date()
        yesterday = today - timedelta(days=1)
        prev_day = yesterday - timedelta(days=1)
        
        rev_today = df[df["date"] == yesterday.strftime("%Y-%m-%d")]["revenue"].sum()
        rev_prev = df[df["date"] == prev_day.strftime("%Y-%m-%d")]["revenue"].sum()
        
        if rev_prev > 0:
            change = (rev_today - rev_prev) / rev_prev
            
            for alert in alerts:
                threshold = alert.threshold or -0.2
                if change <= threshold:
                    # Drop alert
                    subject = f"🚨 Alert: Sales Drop Detected ({change*100:.1f}%)"
                    body = f"Hello,<br><br>A significant sales drop has been detected.<br>Yesterday: ${rev_today:,.0f}<br>Previous: ${rev_prev:,.0f}<br>Change: {change*100:.1f}%"
                    send_email(alert.email_recipient, subject, body)
                elif change >= 0.5:
                    # Spike alert
                    subject = f"🚀 Alert: Revenue Spike Detected ({change*100:.1f}%)"
                    body = f"Hello,<br><br>Revenue is spiking!<br>Yesterday: ${rev_today:,.0f}<br>Previous: ${rev_prev:,.0f}<br>Change: {change*100:.1f}%"
                    send_email(alert.email_recipient, subject, body)
                    
    finally:
        db.close()


@celery_app.task(name="backend.app.tasks.process_dynamic_schedules")
def process_dynamic_schedules():
    """
    Heartbeat task that checks DB for tasks that should run now.
    For simplicity in this demo, it just triggers any active daily/weekly tasks 
    that haven't run today.
    """
    db = SessionLocal()
    try:
        from backend.app.models import ScheduledTask
        tasks = db.query(ScheduledTask).filter(ScheduledTask.is_active == True).all()
        
        now = datetime.now()
        for t in tasks:
            if t.task_type == "sales_alert":
                continue # Handled by static hourly beat
            
            # Simple check: has it run in the last 24h?
            should_run = False
            if not t.last_run:
                should_run = True
            else:
                if t.task_type == "daily_report" and (now - t.last_run).total_seconds() > 86000:
                    should_run = True
                elif t.task_type == "weekly_summary" and (now - t.last_run).total_seconds() > 600000:
                    should_run = True
            
            if should_run:
                trigger_scheduled_task.delay(t.id)
                t.last_run = now
        
        db.commit()
    finally:
        db.close()


@celery_app.task(name="backend.app.tasks.trigger_scheduled_task")
def trigger_scheduled_task(task_id: int):
    db = SessionLocal()
    try:
        from backend.app.models import ScheduledTask
        from .tasks import generate_report_task
        
        t = db.query(ScheduledTask).get(task_id)
        if not t: return

        # 1. Generate Report
        res = generate_report_task(t.filters)
        
        # 2. Email it
        if res.get("status") == "ok":
            subject = f"📊 Scheduled Report: {t.name}"
            body = f"Hello,<br><br>Please find your scheduled {t.task_type.replace('_', ' ')} attached.<br>Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
            send_scheduled_email(t.email_recipient, subject, body, report_id=res["report_id"])
            
    finally:
        db.close()


@celery_app.task(name="backend.app.tasks.generate_report")
def generate_report_task(filters: dict | None = None) -> dict:
    import uuid
    f = filters or {}
    db = SessionLocal()
    try:
        rows = crud.query_filtered(db, regions=f.get("regions"), products=f.get("products"),
                                   segments=f.get("segments"), limit=10000)
        if not rows:
            return {"status": "empty", "detail": "No data for report"}
        df = pd.DataFrame([r.__dict__ for r in rows if hasattr(r, '__dict__')])
    finally:
        db.close()

    pdf_bytes = build_pdf_report(df)
    os.makedirs("backend/storage/reports", exist_ok=True)
    rid = str(uuid.uuid4())
    path = os.path.join("backend/storage/reports", f"report-{rid}.pdf")
    with open(path, "wb") as f:
        f.write(pdf_bytes)

    return {"status": "ok", "report_id": rid, "path": path}
