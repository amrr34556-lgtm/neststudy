"""Workspace, subjects CRUD, and student dashboard API routes (/api/v1)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict, Field

from app.auth.dependencies import (
    AuthenticatedContext,
    assert_workspace_access,
    get_authenticated_context,
    get_repository,
)
from app.core.errors import AppError
from app.db.models import AccountStatus, DocumentStatus
from app.db.repository import StudyNestRepository

workspaces_router = APIRouter(tags=["workspaces"])


class WorkspaceItemOut(BaseModel):
    id: uuid.UUID
    name: str
    status: AccountStatus
    created_at: datetime


class UpdateWorkspaceRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=120)


class SubjectOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    name: str
    description: str | None
    color_key: str
    icon_key: str
    document_count: int
    archived_at: datetime | None
    created_at: datetime
    updated_at: datetime


class SubjectListResponse(BaseModel):
    items: list[SubjectOut]
    total: int
    limit: int
    offset: int


class CreateSubjectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    color_key: Literal["indigo", "violet", "emerald", "amber", "rose", "sky"] = "indigo"
    icon_key: Literal["book", "flask", "calculator", "globe", "code", "brain"] = "book"


class UpdateSubjectRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    color_key: Literal["indigo", "violet", "emerald", "amber", "rose", "sky"] | None = None
    icon_key: Literal["book", "flask", "calculator", "globe", "code", "brain"] | None = None
    archived: bool | None = None


class DashboardDocumentSummary(BaseModel):
    id: uuid.UUID
    subject_id: uuid.UUID | None
    title: str
    status: DocumentStatus
    updated_at: datetime


class DashboardResponse(BaseModel):
    workspace_id: uuid.UUID
    subject_count: int
    active_document_count: int
    ready_document_count: int
    processing_document_count: int
    failed_document_count: int
    recent_subjects: list[SubjectOut]
    recent_documents: list[DashboardDocumentSummary]


@workspaces_router.get("/workspaces", response_model=list[WorkspaceItemOut])
async def list_workspaces(
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> list[WorkspaceItemOut]:
    items = repo.list_user_workspaces(ctx.claims.user_id)
    return [
        WorkspaceItemOut(id=w.id, name=w.name, status=w.status, created_at=w.created_at)
        for w in items
    ]


@workspaces_router.get("/workspaces/{workspace_id}", response_model=WorkspaceItemOut)
async def get_workspace(
    workspace_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> WorkspaceItemOut:
    ws = assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    return WorkspaceItemOut(id=ws.id, name=ws.name, status=ws.status, created_at=ws.created_at)


@workspaces_router.patch("/workspaces/{workspace_id}", response_model=WorkspaceItemOut)
async def update_workspace(
    workspace_id: uuid.UUID,
    body: UpdateWorkspaceRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> WorkspaceItemOut:
    ws = repo.update_workspace_name(workspace_id, ctx.claims.user_id, body.name)
    return WorkspaceItemOut(id=ws.id, name=ws.name, status=ws.status, created_at=ws.created_at)


@workspaces_router.get("/workspaces/{workspace_id}/subjects", response_model=SubjectListResponse)
async def list_subjects(
    workspace_id: uuid.UUID,
    search: str | None = Query(default=None, max_length=120),
    include_archived: bool = Query(default=False),
    sort_by: Literal["updated_desc", "created_desc", "name_asc"] = Query(default="updated_desc"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> SubjectListResponse:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    items, total = repo.list_subjects(
        workspace_id,
        search=search,
        include_archived=include_archived,
        sort_by=sort_by,
        limit=limit,
        offset=offset,
    )
    return SubjectListResponse(
        items=[
            SubjectOut(
                id=s.id,
                workspace_id=s.workspace_id,
                name=s.name,
                description=s.description,
                color_key=s.color_key,
                icon_key=s.icon_key,
                document_count=repo.count_subject_documents(workspace_id, s.id),
                archived_at=s.archived_at,
                created_at=s.created_at,
                updated_at=s.updated_at,
            )
            for s in items
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@workspaces_router.post(
    "/workspaces/{workspace_id}/subjects",
    response_model=SubjectOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_subject(
    workspace_id: uuid.UUID,
    body: CreateSubjectRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> SubjectOut:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    subject = repo.create_subject(
        workspace_id=workspace_id,
        user_id=ctx.claims.user_id,
        name=body.name,
        description=body.description,
        color_key=body.color_key,
        icon_key=body.icon_key,
    )
    return SubjectOut(
        id=subject.id,
        workspace_id=subject.workspace_id,
        name=subject.name,
        description=subject.description,
        color_key=subject.color_key,
        icon_key=subject.icon_key,
        document_count=0,
        archived_at=subject.archived_at,
        created_at=subject.created_at,
        updated_at=subject.updated_at,
    )


@workspaces_router.get(
    "/workspaces/{workspace_id}/subjects/{subject_id}",
    response_model=SubjectOut,
)
async def get_subject(
    workspace_id: uuid.UUID,
    subject_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> SubjectOut:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    subject = repo.get_subject(workspace_id, subject_id)
    if subject is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Subject not found.")
    return SubjectOut(
        id=subject.id,
        workspace_id=subject.workspace_id,
        name=subject.name,
        description=subject.description,
        color_key=subject.color_key,
        icon_key=subject.icon_key,
        document_count=repo.count_subject_documents(workspace_id, subject.id),
        archived_at=subject.archived_at,
        created_at=subject.created_at,
        updated_at=subject.updated_at,
    )


@workspaces_router.patch(
    "/workspaces/{workspace_id}/subjects/{subject_id}",
    response_model=SubjectOut,
)
async def update_subject(
    workspace_id: uuid.UUID,
    subject_id: uuid.UUID,
    body: UpdateSubjectRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> SubjectOut:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    subject = repo.update_subject(
        workspace_id,
        subject_id,
        name=body.name,
        description=body.description,
        color_key=body.color_key,
        icon_key=body.icon_key,
        archived=body.archived,
    )
    return SubjectOut(
        id=subject.id,
        workspace_id=subject.workspace_id,
        name=subject.name,
        description=subject.description,
        color_key=subject.color_key,
        icon_key=subject.icon_key,
        document_count=repo.count_subject_documents(workspace_id, subject.id),
        archived_at=subject.archived_at,
        created_at=subject.created_at,
        updated_at=subject.updated_at,
    )


@workspaces_router.delete(
    "/workspaces/{workspace_id}/subjects/{subject_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_subject(
    workspace_id: uuid.UUID,
    subject_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> None:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    repo.delete_subject(workspace_id, subject_id)


@workspaces_router.get(
    "/workspaces/{workspace_id}/dashboard",
    response_model=DashboardResponse,
)
async def get_dashboard(
    workspace_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> DashboardResponse:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    summary = repo.get_dashboard_summary(workspace_id)
    return DashboardResponse(
        workspace_id=summary.workspace_id,
        subject_count=summary.subject_count,
        active_document_count=summary.active_document_count,
        ready_document_count=summary.ready_document_count,
        processing_document_count=summary.processing_document_count,
        failed_document_count=summary.failed_document_count,
        recent_subjects=[
            SubjectOut(
                id=s.id,
                workspace_id=s.workspace_id,
                name=s.name,
                description=s.description,
                color_key=s.color_key,
                icon_key=s.icon_key,
                document_count=repo.count_subject_documents(workspace_id, s.id),
                archived_at=s.archived_at,
                created_at=s.created_at,
                updated_at=s.updated_at,
            )
            for s in summary.recent_subjects
        ],
        recent_documents=[
            DashboardDocumentSummary(
                id=d.id,
                subject_id=d.subject_id,
                title=d.title,
                status=d.status,
                updated_at=d.updated_at,
            )
            for d in summary.recent_documents
        ],
    )
