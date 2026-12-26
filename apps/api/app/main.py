"""FastAPI application entrypoint for StudyNest."""

from __future__ import annotations

import secrets
import uuid
from collections.abc import Awaitable, Callable

from fastapi import Depends, FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.admin import AdminAuditStore
from app.api.v1.chat import ChatStore
from app.api.v1.planner import PlannerStore
from app.api.v1.router import api_v1_router
from app.api.v1.study_tools import StudyToolsStore
from app.auth.jwt import JwtVerifier
from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.core.health import HealthResponse, ReadinessResponse, evaluate_readiness
from app.core.logging import configure_logging
from app.core.rate_limit import RateLimiter
from app.db.repository import StudyNestRepository
from app.db.runtime import bind_services, durable
from app.integrations.billing import SandboxBillingAdapter
from app.integrations.storage import InMemoryStorageAdapter, StorageAdapter
from app.rag.embeddings import (
    DeterministicEmbeddingProvider,
    EmbeddingProvider,
    GeminiEmbeddingProvider,
)
from app.rag.providers import (
    DeterministicGroundedProvider,
    GeminiProvider,
    LLMProvider,
    OpenAIProvider,
    ProviderRouter,
)
from app.services.quotas import QuotaService


def _build_provider_router(settings: Settings) -> ProviderRouter:
    primary: LLMProvider
    fallback: LLMProvider | None = None

    if settings.ai_primary_provider == "openai" and settings.openai_api_key:
        primary = OpenAIProvider(settings.openai_api_key)
    elif settings.ai_primary_provider == "gemini" and settings.gemini_api_key:
        primary = GeminiProvider(
            settings.gemini_api_key,
            model_identifier=settings.gemini_model,
            thinking_level=settings.gemini_thinking_level,
            thinking_budget=settings.gemini_thinking_budget,
        )
    else:
        primary = DeterministicGroundedProvider()

    if settings.ai_fallback_provider == "gemini" and settings.gemini_api_key:
        fallback = GeminiProvider(
            settings.gemini_api_key,
            model_identifier=settings.gemini_model,
            thinking_level=settings.gemini_thinking_level,
            thinking_budget=settings.gemini_thinking_budget,
        )
    elif settings.ai_fallback_provider == "openai" and settings.openai_api_key:
        fallback = OpenAIProvider(settings.openai_api_key)

    return ProviderRouter(primary=primary, fallback=fallback)


def create_app(
    settings_override: Settings | None = None,
    *,
    jwt_hs256_secret: str | None = None,
    repository: StudyNestRepository | None = None,
    storage: StorageAdapter | None = None,
    embedder: EmbeddingProvider | None = None,
    provider_router: ProviderRouter | None = None,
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

    if settings.app_env in {"staging", "production"} and not settings.billing_webhook_secret:
        raise RuntimeError("BILLING_WEBHOOK_SECRET must be explicitly configured in staging/production.")

    if settings.embedding_profile != settings.default_embedding_profile:
        import logging

        logging.getLogger(__name__).warning("Development storage is using the Gemini-compatible embedding profile.")
    app.state.durable = durable(settings)
    if app.state.durable and (repository is not None or storage is not None):
        raise RuntimeError("Use explicit memory persistence for test doubles.")
    if settings.app_env in ("production", "staging") and jwt_hs256_secret:
        raise RuntimeError("Test JWT configuration is disabled.")
    if settings.app_env in ("production", "staging"):
        if not settings.supabase_jwks_url or not settings.supabase_jwks_url.startswith("https://"):
            raise RuntimeError("Supabase JWKS requires HTTPS.")
        for provider in (settings.ai_primary_provider, settings.ai_fallback_provider):
            if (
                provider == "mock"
                or (
                    provider == "openai"
                    and (not settings.openai_api_key or "gpt-4o-mini" not in settings.allowed_model_list)
                )
                or (provider == "gemini" and settings.gemini_model not in settings.allowed_model_list)
            ):
                raise RuntimeError("Configured model must be allowed and have credentials.")
        if "*" in settings.cors_origins:
            raise RuntimeError("Production requires explicit CORS origins.")
    app.state.settings = settings
    app.state.repository = None if app.state.durable else (repository or StudyNestRepository())
    app.state.jwt_verifier = JwtVerifier(settings, hs256_secret=jwt_hs256_secret)
    app.state.rate_limiter = RateLimiter()
    app.state.storage = None if app.state.durable else (storage or InMemoryStorageAdapter())
    default_embedder: EmbeddingProvider = (
        GeminiEmbeddingProvider(settings.gemini_api_key)
        if settings.gemini_api_key and settings.app_env != "test"
        else DeterministicEmbeddingProvider()
    )
    app.state.embedder = embedder or default_embedder
    app.state.provider_router = provider_router or _build_provider_router(settings)
    if not app.state.durable:
        app.state.chat_store = ChatStore()
        app.state.study_store = StudyToolsStore()
        app.state.planner_store = PlannerStore()
        app.state.quota_service = QuotaService()
        app.state.admin_audit_store = AdminAuditStore()
    app.state.billing_adapter = SandboxBillingAdapter(
        webhook_secret=settings.billing_webhook_secret or secrets.token_urlsafe(32)
    )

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
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        if request.url.path.startswith("/api/v1/"):
            response.headers["Cache-Control"] = "no-store"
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
            or (settings.app_env in ("staging", "production") and readiness.status != "ready")
            else status.HTTP_200_OK
        )
        return JSONResponse(status_code=http_status, content=readiness.model_dump())

    app.include_router(api_v1_router, prefix="/api/v1", dependencies=[Depends(bind_services, scope="function")])

    return app


app = create_app()
