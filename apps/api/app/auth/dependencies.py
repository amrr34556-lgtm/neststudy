"""FastAPI authentication, tenant membership, and admin authorization dependencies."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from fastapi import Depends, Header, Request

from app.auth.jwt import JwtVerifier, VerifiedTokenClaims
from app.core.errors import AppError
from app.db.models import AdminRole, ProfileRecord, WorkspaceRecord
from app.db.repository import StudyNestRepository


@dataclass(frozen=True)
class AuthenticatedContext:
    claims: VerifiedTokenClaims
    profile: ProfileRecord
    personal_workspace: WorkspaceRecord
    admin_role: AdminRole | None


def get_repository(request: Request) -> StudyNestRepository:
    repo: StudyNestRepository = request.state.services.repository
    return repo


def get_jwt_verifier(request: Request) -> JwtVerifier:
    verifier: JwtVerifier = request.app.state.jwt_verifier
    return verifier


def get_authenticated_context(
    request: Request,
    authorization: str | None = Header(default=None),
    verifier: JwtVerifier = Depends(get_jwt_verifier),
    repo: StudyNestRepository = Depends(get_repository),
) -> AuthenticatedContext:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise AppError(
            status_code=401,
            code="UNAUTHENTICATED",
            message="Missing bearer authentication token.",
        )

    token = authorization[7:].strip()
    claims = getattr(request.state, "claims", None) or verifier.verify(token)
    profile, ws, _ = repo.ensure_user_bootstrap(claims.user_id)

    if profile.account_status != "active" or ws.status != "active":
        raise AppError(
            status_code=403,
            code="ACCOUNT_SUSPENDED",
            message="This account is not active. Contact support for assistance.",
        )

    admin = repo.get_platform_admin(claims.user_id)
    return AuthenticatedContext(
        claims=claims,
        profile=profile,
        personal_workspace=ws,
        admin_role=admin.role if admin else None,
    )


def require_platform_admin(
    request: Request,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
) -> AuthenticatedContext:
    if ctx.admin_role is None:
        raise AppError(
            status_code=403,
            code="ADMIN_REQUIRED",
            message="Platform administrator privileges are required.",
        )
    if request.method not in ("GET", "HEAD"):
        restricted = request.url.path.endswith(("/settings", "/reconcile"))
        if ctx.admin_role == "support" or (restricted and ctx.admin_role != "super_admin"):
            raise AppError(status_code=403, code="ADMIN_REQUIRED", message="Insufficient administrator role.")
    return ctx


def assert_workspace_access(
    repo: StudyNestRepository,
    workspace_id: uuid.UUID,
    user_id: uuid.UUID,
) -> WorkspaceRecord:
    ws = repo.get_workspace(workspace_id, user_id)
    if ws is None:
        # Return consistent 404 to avoid leaking other tenants' workspace IDs
        raise AppError(status_code=404, code="NOT_FOUND", message="Workspace not found.")
    return ws
