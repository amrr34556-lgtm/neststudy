"""Server-side Supabase JWT verification (signature, issuer, audience, expiry)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

import jwt
from jwt import PyJWKClient

from app.core.config import Settings
from app.core.errors import AppError


@dataclass(frozen=True)
class VerifiedTokenClaims:
    user_id: uuid.UUID
    email: str | None
    role: str
    issuer: str


class JwtVerifier:
    """Verifies bearer JWTs against Supabase JWKS or configured HS256 secret (tests/dev)."""

    def __init__(self, settings: Settings, hs256_secret: str | None = None) -> None:
        self._settings = settings
        self._hs256_secret = hs256_secret
        self._jwks_client: PyJWKClient | None = (
            PyJWKClient(settings.supabase_jwks_url, timeout=5)
            if settings.supabase_jwks_url and not hs256_secret
            else None
        )

    def _expected_issuer(self) -> str | None:
        if self._settings.supabase_url:
            return f"{self._settings.supabase_url.rstrip('/')}/auth/v1"
        return None

    def verify(self, token: str) -> VerifiedTokenClaims:
        if not token or token.count(".") != 2:
            raise AppError(
                status_code=401,
                code="UNAUTHENTICATED",
                message="Invalid or malformed authentication token.",
            )

        expected_issuer = self._expected_issuer()

        try:
            if self._hs256_secret:
                payload = jwt.decode(
                    token,
                    self._hs256_secret,
                    algorithms=["HS256"],
                    audience="authenticated",
                    issuer=expected_issuer,
                    options={
                        "require": ["sub", "exp", "aud"],
                        "verify_exp": True,
                        "verify_aud": True,
                        "verify_iss": expected_issuer is not None,
                    },
                )
            elif self._jwks_client is not None:
                signing_key = self._jwks_client.get_signing_key_from_jwt(token)
                payload = jwt.decode(
                    token,
                    signing_key.key,
                    algorithms=["RS256", "ES256"],
                    audience="authenticated",
                    issuer=expected_issuer,
                    options={
                        "require": ["sub", "exp", "aud"],
                        "verify_exp": True,
                        "verify_aud": True,
                        "verify_iss": expected_issuer is not None,
                    },
                )
            else:
                raise AppError(
                    status_code=503,
                    code="AUTH_NOT_CONFIGURED",
                    message="Authentication verification is not configured.",
                )
        except AppError:
            raise
        except jwt.ExpiredSignatureError as exc:
            raise AppError(
                status_code=401,
                code="TOKEN_EXPIRED",
                message="Authentication session has expired. Please sign in again.",
            ) from exc
        except jwt.PyJWKClientConnectionError as exc:
            raise AppError(
                status_code=503, code="AUTH_UNAVAILABLE", message="Session verification unavailable."
            ) from exc
        except jwt.PyJWTError as exc:
            raise AppError(
                status_code=401,
                code="UNAUTHENTICATED",
                message="Invalid authentication token.",
            ) from exc

        if payload.get("role", "authenticated") != "authenticated":
            raise AppError(status_code=401, code="UNAUTHENTICATED", message="User session required.")
        sub = payload.get("sub")
        try:
            user_id = uuid.UUID(str(sub))
        except (ValueError, TypeError) as exc:
            raise AppError(
                status_code=401,
                code="UNAUTHENTICATED",
                message="Authentication token is missing a valid subject.",
            ) from exc

        return VerifiedTokenClaims(
            user_id=user_id,
            email=str(payload["email"]) if payload.get("email") else None,
            role=str(payload.get("role", "authenticated")),
            issuer=str(payload.get("iss", "")),
        )
