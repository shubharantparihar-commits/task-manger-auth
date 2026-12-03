import logging

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Task, User
from app.schemas.task import (
    PriorityType,
    StatusType,
    TaskCreate,
    TaskUpdate,
)

logger = logging.getLogger(__name__)


class DuplicateTitleError(Exception):
    def __init__(self, title: str) -> None:
        self.title = title
        super().__init__(f"Title already exists: {title}")


def get_user_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")
    return user


def get_task_for_user(db: Session, task_id: int, user_id: int) -> Task:
    task = db.scalars(
        select(Task).where(Task.id == task_id, Task.user_id == user_id)
    ).first()
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    return task


def ensure_unique_title(
    db: Session, title: str, user_id: int, exclude_id: int | None = None
) -> None:
    cleaned = title.strip().lower()
    statement = select(Task).where(
        func.lower(func.trim(Task.title)) == cleaned, Task.user_id == user_id
    )

    if exclude_id is not None:
        statement = statement.where(Task.id != exclude_id)
    existing_task = db.scalars(statement).first()

    if existing_task is not None:
        raise DuplicateTitleError(title)


def create_task(db: Session, task: TaskCreate, user_id: int) -> Task:
    ensure_unique_title(db, task.title, user_id)
    row = Task(
        title=task.title,
        description=task.description,
        status=task.status,
        priority=task.priority,
        user_id=user_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    logger.info("Created task %s", row.id)
    return row


def get_tasks(
    db: Session,
    user_id: int,
    status: StatusType | None = None,
    priority: PriorityType | None = None,
    q: str | None = None,
    skip: int = 0,
    limit: int = 10,
) -> list[Task]:
    statement = select(Task).where(Task.user_id == user_id)

    if status is not None:
        statement = statement.where(Task.status == status)
    if priority is not None:
        statement = statement.where(Task.priority == priority)
    if q is not None:
        statement = statement.where(Task.title.ilike(f"%{q}%"))

    statement = statement.order_by(Task.id).offset(skip).limit(limit)
    return list(db.scalars(statement))


def get_task(db: Session, task_id: int, user_id: int) -> Task:
    return get_task_for_user(db, task_id, user_id)


def get_tasks_for_user(db: Session, user_id: int, current_user_id: int) -> list[Task]:
    if user_id != current_user_id:
        raise HTTPException(status_code=404, detail="User not found.")
    user = get_user_or_404(db, user_id)
    return list(user.tasks)


def replace_task(db: Session, task_id: int, user_id: int, task: TaskCreate) -> Task:
    existing = get_task_for_user(db, task_id, user_id)
    get_user_or_404(db, user_id)
    ensure_unique_title(db, task.title, user_id, exclude_id=task_id)
    existing.title = task.title
    existing.description = task.description
    existing.status = task.status
    existing.priority = task.priority
    existing.user_id = user_id
    db.commit()
    db.refresh(existing)
    logger.info("Replaced task %s", task_id)
    return existing


def update_task(db: Session, task_id: int, user_id: int, task: TaskUpdate) -> Task:
    existing = get_task_for_user(db, task_id, user_id)
    updates = task.model_dump(exclude_unset=True)
    if "title" in updates and updates["title"] is not None:
        ensure_unique_title(db, updates["title"], user_id, exclude_id=task_id)
    for field, value in updates.items():
        setattr(existing, field, value)
    db.commit()
    db.refresh(existing)
    logger.info("Updated task %s", task_id)
    return existing


def delete_task(db: Session, task_id: int, user_id: int) -> None:
    existing = get_task_for_user(db, task_id, user_id)
    db.delete(existing)
    db.commit()
    logger.info("Deleted task %s", task_id)
