"""Account, profile, preferences, onboarding, and admin guard routes (/api/v1)."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, Depends, Request
from pydantic import BaseModel, ConfigDict, Field

from app.auth.dependencies import (
    AuthenticatedContext,
    get_authenticated_context,
    get_repository,
    require_platform_admin,
)
from app.core.rate_limit import RateLimiter
from app.db.models import AccountStatus, AdminRole, LearningLevel, ResponseStyle, ThemeMode
from app.db.repository import StudyNestRepository

account_router = APIRouter(tags=["account"])


class ProfileOut(BaseModel):
    user_id: uuid.UUID
    display_name: str
    locale: str
    timezone: str
    account_status: AccountStatus
    onboarded_at: datetime | None


class WorkspaceOut(BaseModel):
    id: uuid.UUID
    name: str
    status: AccountStatus


class PreferencesOut(BaseModel):
    preferred_language: str
    theme: ThemeMode
    learning_level: LearningLevel
    response_style: ResponseStyle
    daily_goal_minutes: int
    notifications: dict[str, object]
    accessibility: dict[str, object]


class MeResponse(BaseModel):
    profile: ProfileOut
    workspace: WorkspaceOut
    preferences: PreferencesOut
    is_admin: bool
    admin_role: AdminRole | None


class UpdateProfileRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    locale: str | None = Field(default=None, min_length=2, max_length=16)
    timezone: str | None = Field(default=None, min_length=2, max_length=64)


class UpdatePreferencesRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preferred_language: str | None = Field(default=None, min_length=2, max_length=16)
    theme: ThemeMode | None = None
    learning_level: LearningLevel | None = None
    response_style: ResponseStyle | None = None
    daily_goal_minutes: int | None = Field(default=None, ge=5, le=720)
    notifications: dict[str, object] | None = None
    accessibility: dict[str, object] | None = None


class OnboardingRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    display_name: str | None = Field(default=None, min_length=1, max_length=120)
    timezone: str | None = Field(default=None, min_length=2, max_length=64)
    preferred_language: str | None = Field(default=None, min_length=2, max_length=16)
    learning_level: LearningLevel | None = None
    response_style: ResponseStyle | None = None
    daily_goal_minutes: int | None = Field(default=None, ge=5, le=720)


class PasswordResetNoticeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(min_length=3, max_length=254)


class PasswordResetNoticeResponse(BaseModel):
    message: str


@account_router.get("/me", response_model=MeResponse)
async def get_me(
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> MeResponse:
    profile, ws, prefs = repo.ensure_user_bootstrap(ctx.claims.user_id)
    return MeResponse(
        profile=ProfileOut(
            user_id=profile.user_id,
            display_name=profile.display_name,
            locale=profile.locale,
            timezone=profile.timezone,
            account_status=profile.account_status,
            onboarded_at=profile.onboarded_at,
        ),
        workspace=WorkspaceOut(id=ws.id, name=ws.name, status=ws.status),
        preferences=PreferencesOut(
            preferred_language=prefs.preferred_language,
            theme=prefs.theme,
            learning_level=prefs.learning_level,
            response_style=prefs.response_style,
            daily_goal_minutes=prefs.daily_goal_minutes,
            notifications=prefs.notifications,
            accessibility=prefs.accessibility,
        ),
        is_admin=ctx.admin_role is not None,
        admin_role=ctx.admin_role,
    )


@account_router.put("/me", response_model=ProfileOut)
async def update_me(
    body: UpdateProfileRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> ProfileOut:
    profile = repo.update_profile(
        ctx.claims.user_id,
        display_name=body.display_name,
        locale=body.locale,
        timezone=body.timezone,
    )
    return ProfileOut(
        user_id=profile.user_id,
        display_name=profile.display_name,
        locale=profile.locale,
        timezone=profile.timezone,
        account_status=profile.account_status,
        onboarded_at=profile.onboarded_at,
    )


@account_router.get("/me/preferences", response_model=PreferencesOut)
async def get_my_preferences(
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> PreferencesOut:
    _, _, prefs = repo.ensure_user_bootstrap(ctx.claims.user_id)
    return PreferencesOut(
        preferred_language=prefs.preferred_language,
        theme=prefs.theme,
        learning_level=prefs.learning_level,
        response_style=prefs.response_style,
        daily_goal_minutes=prefs.daily_goal_minutes,
        notifications=prefs.notifications,
        accessibility=prefs.accessibility,
    )


@account_router.patch("/me/preferences", response_model=PreferencesOut)
async def patch_my_preferences(
    body: UpdatePreferencesRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> PreferencesOut:
    prefs = repo.update_preferences(
        ctx.claims.user_id,
        preferred_language=body.preferred_language,
        theme=body.theme,
        learning_level=body.learning_level,
        response_style=body.response_style,
        daily_goal_minutes=body.daily_goal_minutes,
        notifications=body.notifications,
        accessibility=body.accessibility,
    )
    return PreferencesOut(
        preferred_language=prefs.preferred_language,
        theme=prefs.theme,
        learning_level=prefs.learning_level,
        response_style=prefs.response_style,
        daily_goal_minutes=prefs.daily_goal_minutes,
        notifications=prefs.notifications,
        accessibility=prefs.accessibility,
    )


@account_router.post("/onboarding", response_model=MeResponse)
async def submit_onboarding(
    body: OnboardingRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
) -> MeResponse:
    profile, ws, prefs = repo.complete_onboarding(
        ctx.claims.user_id,
        display_name=body.display_name,
        timezone=body.timezone,
        preferred_language=body.preferred_language,
        learning_level=body.learning_level,
        response_style=body.response_style,
        daily_goal_minutes=body.daily_goal_minutes,
    )
    return MeResponse(
        profile=ProfileOut(
            user_id=profile.user_id,
            display_name=profile.display_name,
            locale=profile.locale,
            timezone=profile.timezone,
            account_status=profile.account_status,
            onboarded_at=profile.onboarded_at,
        ),
        workspace=WorkspaceOut(id=ws.id, name=ws.name, status=ws.status),
        preferences=PreferencesOut(
            preferred_language=prefs.preferred_language,
            theme=prefs.theme,
            learning_level=prefs.learning_level,
            response_style=prefs.response_style,
            daily_goal_minutes=prefs.daily_goal_minutes,
            notifications=prefs.notifications,
            accessibility=prefs.accessibility,
        ),
        is_admin=ctx.admin_role is not None,
        admin_role=ctx.admin_role,
    )


@account_router.post("/auth/password-reset-request", response_model=PasswordResetNoticeResponse)
async def request_password_reset(
    body: PasswordResetNoticeRequest,
    request: Request,
) -> PasswordResetNoticeResponse:
    """Rate-limited generic reset endpoint; never reveals whether an email exists."""
    limiter: RateLimiter = request.app.state.rate_limiter
    client_host = request.client.host if request.client else "unknown"
    if request.app.state.durable:
        from starlette.concurrency import run_in_threadpool

        from app.db.runtime import check_limit

        dsn = request.app.state.settings.database_url
        await run_in_threadpool(check_limit, dsn, f"reset-host:{client_host}", 20, 300)
        await run_in_threadpool(check_limit, dsn, f"reset:{body.email.strip().lower()}", 5, 300)
    else:
        limiter.check(f"pw-reset:{client_host}:{body.email.strip().lower()}", limit=5, window_seconds=300)
    return PasswordResetNoticeResponse(
        message="If an account matches that email address, a password reset link will be sent."
    )


@account_router.get("/admin/ping", tags=["admin"])
async def admin_ping(
    ctx: AuthenticatedContext = Depends(require_platform_admin),
) -> dict[str, object]:
    """Server-guarded admin verification endpoint."""
    return {"ok": True, "admin_role": ctx.admin_role}
