"""Phase 7 Study Planner, Honest Progress Analytics, and Account Export/Deletion APIs."""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, Request, status
from pydantic import BaseModel, ConfigDict, Field

from app.api.v1.study_tools import StudyToolsStore
from app.auth.dependencies import (
    AuthenticatedContext,
    assert_workspace_access,
    get_authenticated_context,
    get_repository,
)
from app.core.errors import AppError
from app.db.repository import StudyNestRepository

planner_router = APIRouter(tags=["planner"])


@dataclass
class TaskRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    user_id: uuid.UUID
    subject_id: uuid.UUID | None
    title: str
    due_at: datetime | None
    estimated_minutes: int | None
    priority: Literal["low", "medium", "high"]
    status: Literal["todo", "in_progress", "completed"]
    completed_at: datetime | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class DeletionRequestRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    user_id: uuid.UUID
    scope: Literal["export", "account_deletion"]
    status: Literal["requested", "completed"]
    requested_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class PlannerStore:
    def __init__(self) -> None:
        self.tasks: dict[uuid.UUID, TaskRecord] = {}
        self.privacy_requests: dict[uuid.UUID, DeletionRequestRecord] = {}


def get_planner_store(request: Request) -> PlannerStore:
    store: PlannerStore = request.state.services.planner_store
    return store


class CreateTaskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)
    subject_id: uuid.UUID | None = None
    due_at: datetime | None = None
    estimated_minutes: int | None = Field(default=None, ge=5, le=600)
    priority: Literal["low", "medium", "high"] = "medium"


class UpdateTaskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=1, max_length=200)
    status: Literal["todo", "in_progress", "completed"] | None = None
    priority: Literal["low", "medium", "high"] | None = None
    due_at: datetime | None = None


class TaskOut(BaseModel):
    id: uuid.UUID
    subject_id: uuid.UUID | None
    title: str
    due_at: datetime | None
    estimated_minutes: int | None
    priority: Literal["low", "medium", "high"]
    status: Literal["todo", "in_progress", "completed"]
    completed_at: datetime | None


class ProgressSummaryOut(BaseModel):
    workspace_id: uuid.UUID
    range_days: int
    timezone: str
    tasks_total: int
    tasks_completed: int
    flashcards_reviewed: int
    quiz_attempts_submitted: int
    quiz_average_percentage: float | None
    note_count: int


@planner_router.get("/workspaces/{workspace_id}/tasks", response_model=list[TaskOut])
async def list_tasks(
    workspace_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: PlannerStore = Depends(get_planner_store),
) -> list[TaskOut]:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    tasks = [t for t in store.tasks.values() if t.workspace_id == workspace_id]
    tasks.sort(key=lambda t: (t.status == "completed", t.due_at or datetime.max.replace(tzinfo=UTC)))
    return [
        TaskOut(
            id=t.id,
            subject_id=t.subject_id,
            title=t.title,
            due_at=t.due_at,
            estimated_minutes=t.estimated_minutes,
            priority=t.priority,
            status=t.status,
            completed_at=t.completed_at,
        )
        for t in tasks
    ]


@planner_router.post(
    "/workspaces/{workspace_id}/tasks",
    response_model=TaskOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_task(
    workspace_id: uuid.UUID,
    body: CreateTaskRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: PlannerStore = Depends(get_planner_store),
) -> TaskOut:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    if body.subject_id is not None and repo.get_subject(workspace_id, body.subject_id) is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Subject not found.")
    task = TaskRecord(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        user_id=ctx.claims.user_id,
        subject_id=body.subject_id,
        title=body.title.strip(),
        due_at=body.due_at,
        estimated_minutes=body.estimated_minutes,
        priority=body.priority,
        status="todo",
    )
    store.tasks[task.id] = task
    return TaskOut(
        id=task.id,
        subject_id=task.subject_id,
        title=task.title,
        due_at=task.due_at,
        estimated_minutes=task.estimated_minutes,
        priority=task.priority,
        status=task.status,
        completed_at=task.completed_at,
    )


@planner_router.patch("/tasks/{task_id}", response_model=TaskOut)
async def update_task(
    task_id: uuid.UUID,
    body: UpdateTaskRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    store: PlannerStore = Depends(get_planner_store),
) -> TaskOut:
    task = store.tasks.get(task_id)
    if task is None or task.workspace_id != ctx.personal_workspace.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Task not found.")
    if body.title is not None:
        task.title = body.title.strip()
    if body.priority is not None:
        task.priority = body.priority
    if body.due_at is not None:
        task.due_at = body.due_at
    if body.status is not None:
        task.status = body.status
        task.completed_at = datetime.now(UTC) if body.status == "completed" else None
    return TaskOut(
        id=task.id,
        subject_id=task.subject_id,
        title=task.title,
        due_at=task.due_at,
        estimated_minutes=task.estimated_minutes,
        priority=task.priority,
        status=task.status,
        completed_at=task.completed_at,
    )


@planner_router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_task(
    task_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    store: PlannerStore = Depends(get_planner_store),
) -> None:
    task = store.tasks.get(task_id)
    if task is None or task.workspace_id != ctx.personal_workspace.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Task not found.")
    del store.tasks[task_id]


@planner_router.get("/workspaces/{workspace_id}/progress", response_model=ProgressSummaryOut)
async def get_progress(
    workspace_id: uuid.UUID,
    request: Request,
    days: int = Query(default=30, ge=1, le=365),
    timezone: str = Query(default="UTC", max_length=64),
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    planner: PlannerStore = Depends(get_planner_store),
) -> ProgressSummaryOut:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    study_store: StudyToolsStore = request.state.services.study_store

    tasks = [t for t in planner.tasks.values() if t.workspace_id == workspace_id]
    completed_tasks = sum(1 for t in tasks if t.status == "completed")
    submitted_attempts = [
        a
        for a in study_store.attempts.values()
        if a.workspace_id == workspace_id and a.status == "submitted" and a.max_points > 0
    ]
    avg_pct: float | None = None
    if submitted_attempts:
        avg_pct = round(
            sum(((a.score_points or 0) / a.max_points) * 100.0 for a in submitted_attempts) / len(submitted_attempts),
            1,
        )

    note_count = sum(1 for n in study_store.notes.values() if n.workspace_id == workspace_id)
    return ProgressSummaryOut(
        workspace_id=workspace_id,
        range_days=days,
        timezone=timezone,
        tasks_total=len(tasks),
        tasks_completed=completed_tasks,
        flashcards_reviewed=study_store.review_events_count.get(workspace_id, 0),
        quiz_attempts_submitted=len(submitted_attempts),
        quiz_average_percentage=avg_pct,
        note_count=note_count,
    )


@planner_router.post("/account/export")
async def request_data_export(
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    planner: PlannerStore = Depends(get_planner_store),
) -> dict[str, object]:
    workspace_id = ctx.personal_workspace.id
    req = DeletionRequestRecord(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        user_id=ctx.claims.user_id,
        scope="export",
        status="completed",
    )
    planner.privacy_requests[req.id] = req
    _, subject_count = repo.list_subjects(workspace_id, include_archived=True, limit=1, offset=0)
    subjects, _ = repo.list_subjects(workspace_id, include_archived=True, limit=subject_count, offset=0)
    _, document_count = repo.list_documents(workspace_id, limit=1, offset=0)
    docs, _ = repo.list_documents(workspace_id, limit=document_count, offset=0)
    return {
        "request_id": str(req.id),
        "status": req.status,
        "workspace_id": str(workspace_id),
        "subjects": [{"id": str(s.id), "name": s.name} for s in subjects],
        "documents": [{"id": str(d.id), "title": d.title, "status": d.status} for d in docs],
    }


@planner_router.post("/account/deletion", status_code=status.HTTP_202_ACCEPTED)
async def request_account_deletion(
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    planner: PlannerStore = Depends(get_planner_store),
) -> dict[str, object]:
    req = DeletionRequestRecord(
        id=uuid.uuid4(),
        workspace_id=ctx.personal_workspace.id,
        user_id=ctx.claims.user_id,
        scope="account_deletion",
        status="requested",
    )
    planner.privacy_requests[req.id] = req
    return {
        "request_id": str(req.id),
        "status": req.status,
        "notice": "Account deletion request recorded for review. No data has been removed yet.",
    }
