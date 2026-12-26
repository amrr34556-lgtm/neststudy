"""Structured API error responses and exception handlers."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel


class FieldError(BaseModel):
    field: str
    message: str


class ErrorResponse(BaseModel):
    code: str
    message: str
    request_id: str
    field_errors: list[FieldError] | None = None


class AppError(Exception):
    """Sanitized domain/application error mapped to a structured HTTP response."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        field_errors: list[FieldError] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.field_errors = field_errors


def _get_request_id(request: Request) -> str:
    req_id: Any = getattr(request.state, "request_id", None)
    return str(req_id) if req_id else "unknown"


def register_exception_handlers(app: FastAPI) -> None:
    """Attach sanitized structured error handlers to the FastAPI application."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        payload = ErrorResponse(
            code=exc.code,
            message=exc.message,
            request_id=_get_request_id(request),
            field_errors=exc.field_errors,
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(exclude_none=True),
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        field_errors: list[FieldError] = []
        for err in exc.errors():
            loc = ".".join(str(part) for part in err.get("loc", []) if part != "body")
            field_errors.append(
                FieldError(
                    field=loc or "request",
                    message=str(err.get("msg", "Invalid value")),
                )
            )
        payload = ErrorResponse(
            code="VALIDATION_ERROR",
            message="One or more fields are invalid.",
            request_id=_get_request_id(request),
            field_errors=field_errors,
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content=payload.model_dump(exclude_none=True),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHENTICATED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            409: "CONFLICT",
            429: "RATE_LIMITED",
            503: "SERVICE_UNAVAILABLE",
        }
        payload = ErrorResponse(
            code=code_map.get(exc.status_code, "HTTP_ERROR"),
            message=str(exc.detail) if isinstance(exc.detail, str) else "Request failed.",
            request_id=_get_request_id(request),
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=payload.model_dump(exclude_none=True),
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, _exc: Exception) -> JSONResponse:
        # Never expose internal stack traces, SQL, or credentials to clients.
        payload = ErrorResponse(
            code="INTERNAL_SERVER_ERROR",
            message="An unexpected error occurred. Please retry or contact support.",
            request_id=_get_request_id(request),
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=payload.model_dump(exclude_none=True),
        )
