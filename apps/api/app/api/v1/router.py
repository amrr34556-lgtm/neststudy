"""Root router for /api/v1."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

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
