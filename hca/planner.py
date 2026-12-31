from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class Status(StrEnum):
    WAITING = "awaiting_approval"
    APPROVED = "approved"
    REJECTED = "rejected"
    EXECUTING = "executing"
    COMPLETED = "completed"
    FAILED = "failed"
    UNCERTAIN = "uncertain"


class Task(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str = Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")
    title: str = Field(min_length=1, max_length=240)
    priority: int = Field(ge=1, le=5)
    depends_on: list[str] = Field(default_factory=list, max_length=20)


class TaskView(Task):
    status: Status | Literal["planned"]


class Draft(BaseModel):
    """Provider output describes work. Only the backend assigns execution states."""

    model_config = ConfigDict(extra="forbid")
    tasks: list[Task] = Field(min_length=1, max_length=20)
    groceries: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def order_tasks(self) -> "Draft":
        remaining = {task.id: task for task in self.tasks}
        if len(remaining) != len(self.tasks) or "checkout" in remaining:
            raise ValueError("Duplicate or reserved task ID")
        ordered: list[Task] = []
        while remaining:
            ready = [t for t in remaining.values() if not remaining.keys() & set(t.depends_on)]
            if not ready:
                raise ValueError("Cyclic dependencies")
            task = max(ready, key=lambda t: t.priority)
            if not set(task.depends_on) <= {t.id for t in ordered}:
                raise ValueError("Unknown dependency")
            ordered.append(remaining.pop(task.id))
        self.tasks = ordered
        return self


def task_views(draft: Draft, state: Status | None) -> list[TaskView]:
    # For groceries the local planning steps finish when the basket is built.
    views = [
        TaskView(**task.model_dump(), status=Status.COMPLETED if state else "planned")
        for task in draft.tasks
    ]
    if state:
        views.append(TaskView(
            id="checkout", title="Simulate grocery checkout", priority=1,
            depends_on=[t.id for t in draft.tasks], status=state,
        ))
    return views
