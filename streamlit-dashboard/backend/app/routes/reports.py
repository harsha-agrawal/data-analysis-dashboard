from __future__ import annotations
import os
import uuid
import pandas as pd
from fastapi import APIRouter, HTTPException, Depends
from fastapi.responses import FileResponse

from backend.app.db import SessionLocal
from backend.app import crud
from backend.app.tasks import generate_report_task
from celery.result import AsyncResult
import os
from datetime import datetime

router = APIRouter()
from backend.app.auth import get_current_user


@router.post("/")
def create_report(filters: dict | None = None, user: dict = Depends(get_current_user)):
    # enqueue report generation task
    task = generate_report_task.delay(filters or {})
    return {"task_id": task.id}


@router.get("/status/{task_id}")
def report_status(task_id: str, user: dict = Depends(get_current_user)):
    res = AsyncResult(task_id)
    if not res:
        raise HTTPException(status_code=404, detail="Task not found")
    out = {"id": task_id, "state": res.state}
    if res.ready():
        out["result"] = res.result
    return out


@router.get("/download/{report_id}")
def download_report(report_id: str, user: dict = Depends(get_current_user)):
    path = os.path.join("backend/storage/reports", f"report-{report_id}.pdf")
    if not os.path.exists(path):
        raise HTTPException(status_code=404, detail="Report not found")
    return FileResponse(path, media_type='application/pdf', filename=f"lumen_report_{report_id}.pdf")


@router.get("/list")
def list_reports(user: dict = Depends(get_current_user)):
    """Return list of generated reports with metadata."""
    dirpath = os.path.join("backend", "storage", "reports")
    out = []
    if not os.path.exists(dirpath):
        return out
    for fname in sorted(os.listdir(dirpath), reverse=True):
        if not fname.startswith("report-") or not fname.endswith(".pdf"):
            continue
        parts = fname.replace("report-", "").replace(".pdf", "")
        report_id = parts
        full = os.path.join(dirpath, fname)
        stat = os.stat(full)
        out.append({
            "report_id": report_id,
            "file_name": fname,
            "size": stat.st_size,
            "created_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            "download_url": f"/reports/download/{report_id}",
        })
    return out
