from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from app.models.task import TaskStatus, TaskPriority

class TaskBase(BaseModel):
    title: str
    description: Optional[str] = None
    status: TaskStatus = TaskStatus.todo
    priority: TaskPriority = TaskPriority.medium
    due_date: Optional[datetime] = None
    parent_id: Optional[int] = None

class TaskCreate(TaskBase):
    assignee_ids: List[int] = Field(default_factory=list)
    owner_id: Optional[int] = None
    tag_names: List[str] = Field(default_factory=list)  # reserved if tags added later

class TaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None
    due_date: Optional[datetime] = None
    parent_id: Optional[int] = None
    assignee_ids: Optional[List[int]] = None
    owner_id: Optional[int] = None

class TaskRead(TaskBase):
    id: int
    assignees: List[int] = []
    owners: List[int] = []
    created_at: datetime
    updated_at: datetime
    class Config:
        from_attributes = True

class BulkUpdateItem(BaseModel):
    id: int
    data: TaskUpdate

class TaskDependencyInput(BaseModel):
    task_id: int
    depends_on_id: int

class FilterQuery(BaseModel):
    status: Optional[List[TaskStatus]] = None
    priority: Optional[List[TaskPriority]] = None
    assignee_ids: Optional[List[int]] = None
    due_before: Optional[datetime] = None
    due_after: Optional[datetime] = None
    logic: str = "and"  # "and" | "or"
    search: Optional[str] = None
