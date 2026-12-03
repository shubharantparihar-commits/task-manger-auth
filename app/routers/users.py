from typing import Annotated

from fastapi import APIRouter, Depends

from app.database import DbSession
from app.models import User
from app.schemas.task import TaskOut
from app.services import tasks as task_service
from app.services.auth import get_current_user

CurrentUser = Annotated[User, Depends(get_current_user)]
router = APIRouter()


@router.get("/{user_id}/tasks", response_model=list[TaskOut])
def get_user_tasks(user_id: int, db: DbSession, current_user: CurrentUser):
    return task_service.get_tasks_for_user(db, user_id, current_user.id)
