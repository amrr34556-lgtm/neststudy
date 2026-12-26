"""Structure-aware semantic text chunker preserving headings, paragraphs, and page provenance."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from app.rag.parsers import ExtractedPage

CHUNKER_VERSION = "studynest-chunker-v2"
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")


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
    return max(1, int(len(text.split()) * 1.3))


def _split_into_sections(page: ExtractedPage) -> list[tuple[str | None, str]]:
    """Split text on Markdown headings while preserving heading hierarchy as section_path."""
    lines = page.text.splitlines()
    sections: list[tuple[str | None, list[str]]] = []
    current_heading = page.section_path
    buffer: list[str] = []

    for line in lines:
        match = _HEADING_RE.match(line.strip())
        if match:
            if buffer:
                sections.append((current_heading, buffer))
                buffer = []
            current_heading = match.group(2).strip()[:120]
            buffer.append(line.strip())
        else:
            buffer.append(line)

    if buffer:
        sections.append((current_heading, buffer))

    return [(hdr, "\n".join(body).strip()) for hdr, body in sections if "\n".join(body).strip()]


def chunk_pages(
    pages: list[ExtractedPage],
    *,
    target_words: int = 220,
    overlap_words: int = 35,
) -> list[ChunkDraft]:
    """Chunk pages along heading and paragraph boundaries with deterministic overlap."""
    if target_words <= overlap_words:
        raise ValueError("target_words must be strictly greater than overlap_words.")

    chunks: list[ChunkDraft] = []
    chunk_no = 0
    step = target_words - overlap_words

    for page in pages:
        for section_path, section_text in _split_into_sections(page):
            paragraphs = [p.strip() for p in re.split(r"\n\s*\n", section_text) if p.strip()]
            current_words: list[str] = []

            def _flush(words_buf: list[str], sec: str | None, pno: int) -> None:
                nonlocal chunk_no
                content = " ".join(words_buf).strip()
                if not content:
                    return
                chunks.append(
                    ChunkDraft(
                        chunk_no=chunk_no,
                        text_content=content,
                        chunk_sha256=hashlib.sha256(content.encode("utf-8")).hexdigest(),
                        token_estimate=_estimate_tokens(content),
                        section_path=sec,
                        page_start=pno,
                        page_end=pno,
                        chunker_version=CHUNKER_VERSION,
                    )
                )
                chunk_no += 1

            for para in paragraphs:
                p_words = para.split()
                if len(p_words) > target_words:
                    if current_words:
                        _flush(current_words, section_path, page.page_no)
                        current_words = []
                    start = 0
                    while start < len(p_words):
                        _flush(p_words[start : start + target_words], section_path, page.page_no)
                        if start + target_words >= len(p_words):
                            break
                        start += step
                elif len(current_words) + len(p_words) > target_words:
                    _flush(current_words, section_path, page.page_no)
                    tail = current_words[-overlap_words:] if overlap_words > 0 else []
                    current_words = tail + p_words
                else:
                    current_words.extend(p_words)

            if current_words:
                _flush(current_words, section_path, page.page_no)

    return chunks
