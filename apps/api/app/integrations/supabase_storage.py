"""Private Supabase Storage REST access. The browser receives no server credentials."""

import hashlib
from urllib.parse import quote, urlsplit

import httpx

from app.core.config import Settings
from app.core.errors import AppError
from app.integrations.storage import StoredObjectMetadata


class SupabaseStorage:
    def __init__(self, settings: Settings, token: str | None = None, *, transport: httpx.BaseTransport | None = None):
        key = settings.supabase_service_role_key or settings.supabase_publishable_key
        bearer = settings.supabase_service_role_key or token
        if not settings.supabase_url or not key or not bearer:
            raise AppError(status_code=503, code="STORAGE_CONFIG", message="Private storage is unavailable.")
        self.base = settings.supabase_url.rstrip("/") + "/storage/v1"
        self.headers = {"apikey": key}
        if not bearer.startswith("sb_secret_"):
            self.headers["Authorization"] = "Bearer " + bearer
        self.bucket = settings.storage_bucket
        self.transport = transport
        self.removals: list[tuple[str, str]] = []

    def _path(self, bucket: str, key: str) -> str:
        if bucket != self.bucket or not key.startswith("private/") or ".." in key.split("/"):
            raise AppError(status_code=400, code="STORAGE_PATH", message="Invalid storage location.")
        return quote(bucket, safe="") + "/" + quote(key, safe="/")

    def _send(
        self,
        method: str,
        path: str,
        *,
        data: bytes | None = None,
        mime: str | None = None,
        payload: dict[str, object] | None = None,
        missing_ok: bool = False,
    ) -> httpx.Response:
        try:
            with httpx.Client(headers=self.headers, transport=self.transport, timeout=30) as client:
                response = client.request(
                    method, self.base + path, content=data, json=payload, headers={"Content-Type": mime} if mime else {}
                )
            if missing_ok and method == "GET" and response.status_code == 400:
                try:
                    if str(response.json().get("statusCode")) == "404":
                        return httpx.Response(404)
                except (ValueError, AttributeError):
                    pass
            if missing_ok and response.status_code == 404:
                return response
            if response.is_success:
                return response
            if response.status_code == 409:
                raise AppError(status_code=409, code="OBJECT_EXISTS", message="Upload already exists.")
        except httpx.HTTPError:
            pass
        raise AppError(status_code=503, code="STORAGE_ERROR", message="Private storage request failed.")

    def create_signed_upload_url(self, bucket: str, key: str, expires_in_seconds: int = 900) -> str:
        # Supabase uploads use the authenticated session route, never a local HMAC grant.
        raise AppError(status_code=403, code="SESSION_REQUIRED", message="Upload session required.")

    def verify_signed_token(self, bucket: str, key: str, expires_at: int, signature: str, *, method: str) -> bool:
        return False

    def create_signed_download_url(self, bucket: str, key: str, expires_in_seconds: int = 300) -> str:
        path = self._path(bucket, key)
        result = self._send("POST", "/object/sign/" + path, payload={"expiresIn": expires_in_seconds})
        try:
            suffix = result.json()["signedURL"]
            if isinstance(suffix, str) and urlsplit(suffix).path == "/object/sign/" + path:
                return self.base + suffix
        except (ValueError, TypeError, KeyError):
            pass
        raise AppError(status_code=503, code="STORAGE_ERROR", message="Download link unavailable.")

    def put_bytes(
        self, bucket: str, key: str, data: bytes, *, mime: str = "application/octet-stream"
    ) -> StoredObjectMetadata:
        self._send("POST", "/object/" + self._path(bucket, key), data=data, mime=mime)
        return StoredObjectMetadata(bucket, key, len(data), hashlib.sha256(data).hexdigest())

    def get_bytes(self, bucket: str, key: str) -> bytes | None:
        result = self._send("GET", "/object/authenticated/" + self._path(bucket, key), missing_ok=True)
        return None if result.status_code == 404 else result.content

    def delete_object(self, bucket: str, key: str) -> None:
        self._path(bucket, key)
        self.removals.append((bucket, key))

    def remove_committed(self, bucket: str, key: str) -> None:
        self._path(bucket, key)
        self._send("DELETE", "/object/" + quote(bucket, safe=""), payload={"prefixes": [key]}, missing_ok=True)
