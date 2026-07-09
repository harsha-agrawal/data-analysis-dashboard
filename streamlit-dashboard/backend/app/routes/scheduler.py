from __future__ import annotations
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr
from typing import List, Optional, Any
from ..db import get_db
from .. import models, auth
from sqlalchemy.orm import Session
from datetime import datetime

router = APIRouter()

class ScheduledTaskCreate(BaseModel):
    name: str
    task_type: str  # 'daily_report', 'weekly_summary', 'sales_alert'
    email_recipient: EmailStr
    threshold: Optional[float] = None
    filters: Optional[dict] = None

class ScheduledTaskSchema(ScheduledTaskCreate):
    id: int
    is_active: bool
    last_run: Optional[datetime] = None
    created_at: datetime

    class Config:
        orm_mode = True

@router.post("/tasks", response_model=ScheduledTaskSchema)
def create_task(task: ScheduledTaskCreate, db: Session = Depends(get_db), user: dict = Depends(auth.get_current_user_optional)):
    db_task = models.ScheduledTask(**task.dict())
    db.add(db_task)
    db.commit()
    db.refresh(db_task)
    return db_task

@router.get("/tasks", response_model=List[ScheduledTaskSchema])
def list_tasks(db: Session = Depends(get_db), user: dict = Depends(auth.get_current_user_optional)):
    return db.query(models.ScheduledTask).all()

@router.delete("/tasks/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db), user: dict = Depends(auth.get_current_user_optional)):
    db_task = db.query(models.ScheduledTask).get(task_id)
    if not db_task:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(db_task)
    db.commit()
    return {"message": "Task deleted"}

@router.post("/tasks/{task_id}/run")
def trigger_task_now(task_id: int, db: Session = Depends(get_db), user: dict = Depends(auth.get_current_user_optional)):
    """Manually trigger a scheduled task."""
    from ..tasks import trigger_scheduled_task
    db_task = db.query(models.ScheduledTask).get(task_id)
    if not db_task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    trigger_scheduled_task.delay(task_id)
    return {"message": "Task queued for immediate execution"}
