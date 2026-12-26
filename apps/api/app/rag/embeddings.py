"""Typed embedding provider contract, profile registry, Gemini adapter, and deterministic test double."""

from __future__ import annotations

import hashlib
import math
from dataclasses import dataclass
from typing import Protocol

import httpx


@dataclass(frozen=True)
class EmbeddingProfile:
    profile_key: str
    provider: str
    model_identifier: str
    dimensions: int
    metric: str = "cosine"
    normalized: bool = True


EMBEDDING_PROFILE_REGISTRY: dict[str, EmbeddingProfile] = {
    "e001": EmbeddingProfile(
        profile_key="e001",
        provider="openai",
        model_identifier="text-embedding-3-small",
        dimensions=1536,
    ),
    "e002_gemini": EmbeddingProfile(
        profile_key="e002_gemini",
        provider="gemini",
        model_identifier="gemini-embedding-001",
        dimensions=768,
    ),
    "e002_test": EmbeddingProfile(
        profile_key="e002_test",
        provider="mock",
        model_identifier="deterministic-hash-v1",
        dimensions=64,
    ),
}


class EmbeddingProvider(Protocol):
    """Contract for generating fixed-dimension embeddings for an exact profile."""

    def embed_batch(self, texts: list[str], profile: EmbeddingProfile) -> list[list[float]]: ...


class GeminiEmbeddingProvider:
    """Google Gemini semantic embedding adapter (server-only, fixed outputDimensionality)."""

    def __init__(self, api_key: str) -> None:
        self._api_key = api_key

    def embed_batch(self, texts: list[str], profile: EmbeddingProfile) -> list[list[float]]:
        vectors: list[list[float]] = []
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{profile.model_identifier}:embedContent"
        )
        with httpx.Client(timeout=20.0) as client:
            for text in texts:
                resp = client.post(
                    url,
                    headers={"x-goog-api-key": self._api_key},
                    json={
                        "content": {"parts": [{"text": text[:8000]}]},
                        "outputDimensionality": profile.dimensions,
                    },
                )
                resp.raise_for_status()
                values = [float(x) for x in resp.json()["embedding"]["values"]]
                if profile.normalized:
                    norm = math.sqrt(sum(v * v for v in values)) or 1.0
                    values = [v / norm for v in values]
                vectors.append(values)
        return vectors


class DeterministicEmbeddingProvider:
    """Deterministic unit-normalized embedding provider for tests and offline dev."""

    def embed_batch(self, texts: list[str], profile: EmbeddingProfile) -> list[list[float]]:
        vectors: list[list[float]] = []
        dims = profile.dimensions
        for text in texts:
            raw: list[float] = []
            for block_idx in range((dims // 8) + 1):
                digest = hashlib.sha256(
                    f"{profile.profile_key}:{block_idx}:{text}".encode()
                ).digest()
                for offset in range(0, 32, 4):
                    if len(raw) >= dims:
                        break
                    val = int.from_bytes(digest[offset : offset + 4], "big")
                    raw.append((val / 0xFFFFFFFF) * 2.0 - 1.0)
            norm = math.sqrt(sum(v * v for v in raw)) or 1.0
            vectors.append([v / norm for v in raw])
        return vectors


def validate_embedding_vectors(
    vectors: list[list[float]], *, expected_count: int, expected_dimensions: int
) -> None:
    """Reject mismatched counts, wrong dimensions, or non-finite values."""
    if len(vectors) != expected_count:
        raise ValueError(
            f"Embedding provider returned {len(vectors)} vectors; expected {expected_count}."
        )
    for vec in vectors:
        if len(vec) != expected_dimensions:
            raise ValueError(
                f"Embedding vector dimension {len(vec)} does not match profile {expected_dimensions}."
            )
        if not all(math.isfinite(x) for x in vec):
            raise ValueError("Embedding vector contains non-finite values.")
