"""Private object storage adapter with short-lived scoped URLs and test double."""

from __future__ import annotations

import hashlib
import hmac
import time
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class StoredObjectMetadata:
    bucket: str
    key: str
    size_bytes: int
    sha256: str


class StorageAdapter(Protocol):
    """Contract for private tenant-scoped object storage."""

    def create_signed_upload_url(self, bucket: str, key: str, expires_in_seconds: int = 900) -> str: ...

    def create_signed_download_url(self, bucket: str, key: str, expires_in_seconds: int = 300) -> str: ...

    def put_bytes(self, bucket: str, key: str, data: bytes) -> StoredObjectMetadata: ...

    def get_bytes(self, bucket: str, key: str) -> bytes | None: ...

    def delete_object(self, bucket: str, key: str) -> None: ...

    def verify_signed_token(self, bucket: str, key: str, expires_at: int, signature: str) -> bool: ...


class InMemoryStorageAdapter:
    """Deterministic private storage adapter for local tests and CI."""

    def __init__(self, signing_secret: str = "dev-local-storage-signing-key") -> None:
        self._secret = signing_secret.encode("utf-8")
        self._objects: dict[tuple[str, str], bytes] = {}

    def _sign(self, bucket: str, key: str, expires_at: int) -> str:
        msg = f"{bucket}:{key}:{expires_at}".encode()
        return hmac.new(self._secret, msg, hashlib.sha256).hexdigest()

    def create_signed_upload_url(self, bucket: str, key: str, expires_in_seconds: int = 900) -> str:
        expires_at = int(time.time()) + expires_in_seconds
        sig = self._sign(bucket, key, expires_at)
        return f"/api/v1/storage/upload?bucket={bucket}&key={key}&exp={expires_at}&sig={sig}"

    def create_signed_download_url(self, bucket: str, key: str, expires_in_seconds: int = 300) -> str:
        expires_at = int(time.time()) + expires_in_seconds
        sig = self._sign(bucket, key, expires_at)
        return f"/api/v1/storage/download?bucket={bucket}&key={key}&exp={expires_at}&sig={sig}"

    def verify_signed_token(self, bucket: str, key: str, expires_at: int, signature: str) -> bool:
        if int(time.time()) > expires_at:
            return False
        expected = self._sign(bucket, key, expires_at)
        return hmac.compare_digest(expected, signature)

    def put_bytes(self, bucket: str, key: str, data: bytes) -> StoredObjectMetadata:
        self._objects[(bucket, key)] = data
        return StoredObjectMetadata(
            bucket=bucket,
            key=key,
            size_bytes=len(data),
            sha256=hashlib.sha256(data).hexdigest(),
        )

    def get_bytes(self, bucket: str, key: str) -> bytes | None:
        return self._objects.get((bucket, key))

    def delete_object(self, bucket: str, key: str) -> None:
        self._objects.pop((bucket, key), None)
