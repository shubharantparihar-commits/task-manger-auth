from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.database import DbSession
from app.models import User
from app.schemas.task import (
    PriorityType,
    StatusType,
    TaskCreate,
    TaskOut,
    TaskUpdate,
)
from app.services import tasks as task_service
from app.services.auth import get_current_user

CurrentUser = Annotated[User, Depends(get_current_user)]

router = APIRouter()


@router.post("", status_code=201, response_model=TaskOut)
def create_task(task: TaskCreate, db: DbSession, current_user: CurrentUser):
    return task_service.create_task(db, task, current_user.id)


@router.get("", response_model=list[TaskOut])
def get_tasks(
    db: DbSession,
    current_user: CurrentUser,
    status: StatusType | None = None,
    priority: PriorityType | None = None,
    q: str | None = None,
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=10, ge=1, le=100),
):
    return task_service.get_tasks(
        db=db,
        user_id=current_user.id,
        status=status,
        priority=priority,
        q=q,
        skip=skip,
        limit=limit,
    )


@router.get("/{task_id}", response_model=TaskOut)
def get_task(task_id: int, db: DbSession, current_user: CurrentUser):
    return task_service.get_task(db, task_id, current_user.id)


@router.put("/{task_id}", response_model=TaskOut)
def replace_task(
    task_id: int, task: TaskCreate, db: DbSession, current_user: CurrentUser
):
    return task_service.replace_task(db, task_id, current_user.id, task)


@router.patch("/{task_id}", response_model=TaskOut)
def update_task(
    task_id: int, task: TaskUpdate, db: DbSession, current_user: CurrentUser
):
    return task_service.update_task(db, task_id, current_user.id, task)


@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: int, db: DbSession, current_user: CurrentUser):
    task_service.delete_task(db, task_id, current_user.id)
