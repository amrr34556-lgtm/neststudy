"""Deterministic structure-aware text chunker with page/section provenance."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from app.rag.parsers import ExtractedPage

CHUNKER_VERSION = "studynest-chunker-v1"


@dataclass(frozen=True)
class ChunkDraft:
    chunk_no: int
    text_content: str
    chunk_sha256: str
    token_estimate: int
    section_path: str | None
    page_start: int
    page_end: int
    chunker_version: str


def _estimate_tokens(text: str) -> int:
    return max(1, len(text.split()))


def chunk_pages(
    pages: list[ExtractedPage],
    *,
    target_words: int = 180,
    overlap_words: int = 30,
) -> list[ChunkDraft]:
    """Split extracted pages deterministically while preserving page provenance."""
    if target_words <= overlap_words:
        raise ValueError("target_words must be strictly greater than overlap_words.")

    chunks: list[ChunkDraft] = []
    chunk_no = 0
    step = target_words - overlap_words

    for page in pages:
        words = page.text.split()
        if not words:
            continue
        start = 0
        while start < len(words):
            window = words[start : start + target_words]
            content = " ".join(window).strip()
            if content:
                chunks.append(
                    ChunkDraft(
                        chunk_no=chunk_no,
                        text_content=content,
                        chunk_sha256=hashlib.sha256(content.encode("utf-8")).hexdigest(),
                        token_estimate=_estimate_tokens(content),
                        section_path=page.section_path,
                        page_start=page.page_no,
                        page_end=page.page_no,
                        chunker_version=CHUNKER_VERSION,
                    )
                )
                chunk_no += 1
            if start + target_words >= len(words):
                break
            start += step

    return chunks
