"""Root router for /api/v1."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app.api.v1.account import account_router
from app.api.v1.admin import admin_router
from app.api.v1.billing import billing_router
from app.api.v1.chat import chat_router
from app.api.v1.documents import documents_router
from app.api.v1.planner import planner_router
from app.api.v1.study_tools import study_tools_router
from app.api.v1.workspaces import workspaces_router

api_v1_router = APIRouter()


class ApiInfoResponse(BaseModel):
    api_version: str
    service: str
    status: str


@api_v1_router.get("/info", response_model=ApiInfoResponse, tags=["meta"])
async def api_info() -> ApiInfoResponse:
    """Versioned API metadata smoke endpoint."""
    return ApiInfoResponse(
        api_version="v1",
        service="studynest-api",
        status="ok",
    )


api_v1_router.include_router(account_router)
api_v1_router.include_router(workspaces_router)
api_v1_router.include_router(documents_router)
api_v1_router.include_router(chat_router)
api_v1_router.include_router(study_tools_router)
api_v1_router.include_router(planner_router)
api_v1_router.include_router(billing_router)
api_v1_router.include_router(admin_router)
