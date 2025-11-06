from fastapi import APIRouter, Depends, HTTPException, Query
from typing import List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from app.core.deps import get_db, get_current_user, require_role
from app.schemas.task import TaskCreate, TaskRead, TaskUpdate, BulkUpdateItem, TaskDependencyInput, FilterQuery
from app.models.task import Task, TaskAssignment, TaskDependency, TaskStatus, TaskPriority
from app.models.user import User

router = APIRouter(prefix="/tasks", tags=["tasks"])

def _to_read(task: Task) -> TaskRead:
    assignees = [ta.user_id for ta in task.assignments]
    owners = [ta.user_id for ta in task.assignments if ta.is_owner]
    return TaskRead(
        id=task.id,
        title=task.title,
        description=task.description,
        status=task.status,
        priority=task.priority,
        due_date=task.due_date,
        parent_id=task.parent_id,
        assignees=assignees,
        owners=owners,
        created_at=task.created_at,
        updated_at=task.updated_at,
    )

@router.post("/", response_model=TaskRead, dependencies=[Depends(require_role("admin", "manager"))])
def create_task(data: TaskCreate, db: Session = Depends(get_db)):
    task = Task(
        title=data.title,
        description=data.description,
        status=data.status,
        priority=data.priority,
        due_date=data.due_date,
        parent_id=data.parent_id,
    )
    db.add(task)
    db.flush()
    for uid in data.assignee_ids:
        db.add(TaskAssignment(task_id=task.id, user_id=uid, is_owner=False))
    if data.owner_id:
        db.add(TaskAssignment(task_id=task.id, user_id=data.owner_id, is_owner=True))
    db.commit()
    db.refresh(task)
    return _to_read(task)

@router.get("/{task_id}", response_model=TaskRead)
def get_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    if user.role == "user":
        if not any(ta.user_id == user.id for ta in task.assignments):
            raise HTTPException(status_code=403, detail="Access denied")
    return _to_read(task)

@router.get("/", response_model=List[TaskRead])
def list_tasks(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
    status: Optional[List[TaskStatus]] = Query(default=None),
    priority: Optional[List[TaskPriority]] = Query(default=None),
    assignee_ids: Optional[List[int]] = Query(default=None),
    due_before: Optional[str] = None,
    due_after: Optional[str] = None,
    logic: str = "and",
    search: Optional[str] = None,
    skip: int = 0,
    limit: int = 50,
):
    q = db.query(Task)
    # User visibility
    if user.role == "user":
        q = q.join(TaskAssignment).filter(TaskAssignment.user_id == user.id)
    # Filters
    conds = []
    if status:
        conds.append(Task.status.in_(status))
    if priority:
        conds.append(Task.priority.in_(priority))
    if assignee_ids:
        q = q.join(TaskAssignment, Task.id == TaskAssignment.task_id)
        conds.append(TaskAssignment.user_id.in_(assignee_ids))
    from datetime import datetime
    from sqlalchemy import cast, DateTime
    if due_before:
        try:
            dbf = datetime.fromisoformat(due_before)
            conds.append(Task.due_date != None)
            conds.append(Task.due_date <= dbf)
        except Exception:
            pass
    if due_after:
        try:
            dba = datetime.fromisoformat(due_after)
            conds.append(Task.due_date != None)
            conds.append(Task.due_date >= dba)
        except Exception:
            pass
    if search:
        like = f"%{search}%"
        conds.append(or_(Task.title.ilike(like), Task.description.ilike(like)))

    if conds:
        if logic.lower() == "or":
            q = q.filter(or_(*conds))
        else:
            q = q.filter(and_(*conds))

    q = q.offset(skip).limit(limit)
    return [_to_read(t) for t in q.all()]

@router.patch("/{task_id}", response_model=TaskRead)
def update_task(task_id: int, data: TaskUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    # Permissions: owners, managers, admins can update; users can update only their own tasks' status/priority/description
    is_owner = any(ta.user_id == user.id and ta.is_owner for ta in task.assignments)
    if user.role in ["admin", "manager"] or is_owner:
        pass
    elif user.role == "user":
        # restrict fields
        allowed = {"status", "priority", "description"}
        for k, v in data.dict(exclude_unset=True).items():
            if k not in allowed:
                raise HTTPException(status_code=403, detail=f"Users can only update {allowed}")
    else:
        raise HTTPException(status_code=403, detail="Not allowed")

    for field, value in data.dict(exclude_unset=True).items():
        if field in {"assignee_ids", "owner_id"}:
            continue
        setattr(task, field, value)
    # Update assignments if provided
    if data.assignee_ids is not None:
        # remove non-owners not in list
        task.assignments = [ta for ta in task.assignments if ta.is_owner or ta.user_id in set(data.assignee_ids)]
        existing_assignees = {ta.user_id for ta in task.assignments}
        for uid in data.assignee_ids:
            if uid not in existing_assignees:
                task.assignments.append(TaskAssignment(task_id=task.id, user_id=uid, is_owner=False))
    if data.owner_id is not None:
        # ensure single owner
        for ta in task.assignments:
            ta.is_owner = (ta.user_id == data.owner_id)

    db.add(task)
    db.commit()
    db.refresh(task)
    return _to_read(task)

@router.delete("/{task_id}", dependencies=[Depends(require_role("admin", "manager"))])
def delete_task(task_id: int, db: Session = Depends(get_db)):
    t = db.query(Task).filter(Task.id == task_id).first()
    if not t:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete(t)
    db.commit()
    return {"st": True}

@router.post("/bulk", response_model=List[TaskRead], dependencies=[Depends(require_role("admin", "manager"))])
def bulk_update(items: List[BulkUpdateItem], db: Session = Depends(get_db)):
    ids = [i.id for i in items]
    tasks = {t.id: t for t in db.query(Task).filter(Task.id.in_(ids)).all()}
    result: list[TaskRead] = []
    for it in items:
        t = tasks.get(it.id)
        if not t:
            continue
        data = it.data
        for field, value in data.dict(exclude_unset=True).items():
            if field in {"assignee_ids", "owner_id"}:
                continue
            setattr(t, field, value)
        db.add(t)
    db.commit()
    for t in db.query(Task).filter(Task.id.in_(ids)).all():
        result.append(_to_read(t))
    return result

# Dependencies between tasks
@router.post("/dependencies", dependencies=[Depends(require_role("admin", "manager"))])
def add_dependency(payload: TaskDependencyInput, db: Session = Depends(get_db)):
    if payload.task_id == payload.depends_on_id:
        raise HTTPException(status_code=400, detail="Task cannot depend on itself")
    dep = TaskDependency(task_id=payload.task_id, depends_on_id=payload.depends_on_id)
    db.add(dep)
    db.commit()
    return {"st": True}

@router.delete("/dependencies", dependencies=[Depends(require_role("admin", "manager"))])
def remove_dependency(payload: TaskDependencyInput, db: Session = Depends(get_db)):
    dep = db.query(TaskDependency).filter(
        TaskDependency.task_id == payload.task_id,
        TaskDependency.depends_on_id == payload.depends_on_id
    ).first()
    if not dep:
        raise HTTPException(status_code=404, detail="Dependency not found")
    db.delete(dep)
    db.commit()
    return {"st": True}
