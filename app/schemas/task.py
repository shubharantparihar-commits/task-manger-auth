from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

StatusType = Literal["todo", "in_progress", "done"]
PriorityType = Literal["low", "medium", "high"]


class UserCreate(BaseModel):
    name: str = Field(min_length=1, max_length=40)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str


class TaskCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=100)
    description: str
    status: StatusType
    priority: PriorityType


class TaskUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=100)
    description: str | None = None
    status: StatusType | None = None
    priority: PriorityType | None = None

    @model_validator(mode="after")
    def check_at_least_one_field(self) -> "TaskUpdate":
        if not self.model_fields_set:
            raise ValueError("At least one field must be provided for update.")
        return self


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    title: str
    description: str
    status: StatusType
    priority: PriorityType
