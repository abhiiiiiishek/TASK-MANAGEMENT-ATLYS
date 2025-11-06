from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, case
from typing import Dict, Any, List
from datetime import datetime, timezone
from app.core.deps import get_db, require_role, get_current_user
from app.models.task import Task, TaskAssignment, TaskStatus
from app.models.user import User

router = APIRouter(prefix="/analytics", tags=["analytics"])

@router.get("/distribution", dependencies=[Depends(require_role("admin", "manager"))])
def task_distribution(db: Session = Depends(get_db)):
    # Distribution per user by status, and overdue count
    sub = db.query(
        TaskAssignment.user_id.label("user_id"),
        Task.status.label("status"),
        func.count(Task.id).label("cnt"),
        func.sum(case((Task.due_date < func.now(), 1), else_=0)).label("overdue")
    ).join(Task, Task.id == TaskAssignment.task_id).group_by(TaskAssignment.user_id, Task.status).subquery()

    rows = db.query(
        sub.c.user_id,
        sub.c.status,
        sub.c.cnt,
        sub.c.overdue
    ).all()

    out: Dict[str, Dict[str, Any]] = {}
    for user_id, status, cnt, overdue in rows:
        u = out.setdefault(str(user_id), {"by_status": {}, "overdue": 0})
        u["by_status"][status] = int(cnt)
        u["overdue"] += int(overdue)
    return out

@router.get("/my/overdue")
def my_overdue(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    q = db.query(Task).join(TaskAssignment).filter(TaskAssignment.user_id == user.id, Task.due_date != None, Task.due_date < func.now(), Task.status != TaskStatus.done)
    return {"count": q.count()}
