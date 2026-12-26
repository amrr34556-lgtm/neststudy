"""FastAPI application entrypoint for StudyNest."""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.auth.jwt import JwtVerifier
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.health import HealthResponse, ReadinessResponse, evaluate_readiness
from app.core.logging import configure_logging
from app.core.rate_limit import RateLimiter
from app.db.repository import StudyNestRepository
from app.integrations.storage import InMemoryStorageAdapter, StorageAdapter
from app.rag.embeddings import DeterministicEmbeddingProvider, EmbeddingProvider


def create_app(
    settings_override: Settings | None = None,
    *,
    jwt_hs256_secret: str | None = None,
    repository: StudyNestRepository | None = None,
    storage: StorageAdapter | None = None,
    embedder: EmbeddingProvider | None = None,
) -> FastAPI:
    """Create and configure the StudyNest FastAPI application."""
    settings = settings_override or get_settings()
    configure_logging(settings.log_level)

    app = FastAPI(
        title="StudyNest API",
        version="0.1.0",
        docs_url="/docs" if settings.app_env != "production" else None,
        redoc_url="/redoc" if settings.app_env != "production" else None,
    )

    app.state.settings = settings
    app.state.repository = repository or StudyNestRepository()
    app.state.jwt_verifier = JwtVerifier(settings, hs256_secret=jwt_hs256_secret)
    app.state.rate_limiter = RateLimiter()
    app.state.storage = storage or InMemoryStorageAdapter()
    app.state.embedder = embedder or DeterministicEmbeddingProvider()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Request-Id"],
    )

    @app.middleware("http")
    async def request_id_middleware(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        incoming = request.headers.get("X-Request-Id")
        request_id = incoming.strip()[:64] if incoming and incoming.strip() else str(uuid.uuid4())
        request.state.request_id = request_id
        response = await call_next(request)
        response.headers["X-Request-Id"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    register_exception_handlers(app)

    @app.get(
        "/healthz",
        response_model=HealthResponse,
        tags=["health"],
        summary="Liveness probe",
    )
    async def healthz() -> HealthResponse:
        return HealthResponse(
            status="ok",
            service="studynest-api",
            environment=settings.app_env,
        )

    @app.get(
        "/readyz",
        response_model=ReadinessResponse,
        tags=["health"],
        summary="Readiness probe with dependency status",
    )
    async def readyz() -> JSONResponse:
        readiness = await evaluate_readiness(settings)
        http_status = (
            status.HTTP_503_SERVICE_UNAVAILABLE
            if readiness.status == "not_ready"
            else status.HTTP_200_OK
        )
        return JSONResponse(status_code=http_status, content=readiness.model_dump())

    app.include_router(api_v1_router, prefix="/api/v1")

    return app


app = create_app()
