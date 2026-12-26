"""Tenant-scoped hybrid RRF retrieval, multi-turn query rewriting, and citation allowlist."""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass

from app.db.models import DocumentChunkRecord, DocumentRecord
from app.db.repository import StudyNestRepository
from app.rag.embeddings import EMBEDDING_PROFILE_REGISTRY, EmbeddingProvider
from app.rag.providers import EvidenceChunk

_FOLLOWUP_PATTERNS = re.compile(
    r"\b(it|that|this|those|these|they|them|second|previous|above|more detail|elaborate|explain further)\b",
    re.IGNORECASE,
)


def _tokenize(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]{2,}", text.lower()) if len(t) >= 2}


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


def rewrite_followup_query(query: str, recent_user_queries: list[str]) -> str:
    """Resolve short follow-up questions against recent user turns for better retrieval recall."""
    cleaned = query.strip()
    if not recent_user_queries:
        return cleaned
    if len(cleaned.split()) <= 10 and _FOLLOWUP_PATTERNS.search(cleaned):
        anchor = recent_user_queries[-1].strip()
        if anchor and anchor.lower() != cleaned.lower():
            return f"{anchor} — {cleaned}"
    return cleaned


@dataclass(frozen=True)
class RetrievalResult:
    evidence: list[EvidenceChunk]
    candidate_count: int
    effective_query: str


def retrieve_scoped_evidence(
    *,
    repo: StudyNestRepository,
    embedder: EmbeddingProvider,
    workspace_id: uuid.UUID,
    query: str,
    profile_key: str,
    subject_id: uuid.UUID | None = None,
    document_ids: list[uuid.UUID] | None = None,
    recent_user_queries: list[str] | None = None,
    top_k: int = 6,
    max_per_document: int = 3,
    min_lexical_overlap: float = 0.08,
    min_semantic_cosine: float = 0.58,
) -> RetrievalResult:
    """Retrieve relevant chunks strictly within workspace_id using Hybrid RRF + diversity cap."""
    effective_query = rewrite_followup_query(query, recent_user_queries or [])

    all_docs, _ = repo.list_documents(
        workspace_id,
        subject_id=subject_id,
        status="ready",
        limit=500,
        offset=0,
    )
    allowed_set = set(document_ids) if document_ids is not None else None
    scoped_docs: list[DocumentRecord] = [
        d for d in all_docs if allowed_set is None or d.id in allowed_set
    ]
    if not scoped_docs:
        return RetrievalResult(evidence=[], candidate_count=0, effective_query=effective_query)

    profile = EMBEDDING_PROFILE_REGISTRY.get(profile_key) or EMBEDDING_PROFILE_REGISTRY["e001"]
    q_vec = embedder.embed_batch([effective_query], profile)[0]
    q_tokens = _tokenize(effective_query)

    candidates: list[tuple[float, float, DocumentRecord, DocumentChunkRecord]] = []
    for doc in scoped_docs:
        if doc.active_revision_id is None:
            continue
        chunks = repo.get_ready_chunks(workspace_id, doc.id)
        embs = {
            e.chunk_id: e
            for e in repo.get_chunk_embeddings(doc.active_revision_id, profile.profile_key)
        }
        for chunk in chunks:
            c_tokens = _tokenize(chunk.text_content)
            overlap = (len(q_tokens & c_tokens) / max(1, len(q_tokens))) if q_tokens else 0.0
            emb = embs.get(chunk.id)
            vec_score = _cosine_similarity(q_vec, emb.vector) if emb is not None else 0.0
            candidates.append((vec_score, overlap, doc, chunk))

    if not candidates:
        return RetrievalResult(evidence=[], candidate_count=0, effective_query=effective_query)

    # Reciprocal Rank Fusion (RRF, k=60) over vector rank + lexical rank
    by_vec = sorted(range(len(candidates)), key=lambda i: candidates[i][0], reverse=True)
    by_lex = sorted(range(len(candidates)), key=lambda i: candidates[i][1], reverse=True)
    vec_rank = {idx: rank for rank, idx in enumerate(by_vec, start=1)}
    lex_rank = {idx: rank for rank, idx in enumerate(by_lex, start=1)}

    rrf_scored: list[tuple[float, float, float, DocumentRecord, DocumentChunkRecord]] = []
    for idx, (vec_score, overlap, doc, chunk) in enumerate(candidates):
        rrf = (1.0 / (60 + vec_rank[idx])) + (1.0 / (60 + lex_rank[idx]))
        rrf_scored.append((rrf, vec_score, overlap, doc, chunk))

    rrf_scored.sort(key=lambda row: row[0], reverse=True)

    # Keep chunks with either lexical support OR strong real semantic cosine similarity (non-mock)
    is_real_semantic = profile.provider != "mock"
    relevant = [
        row
        for row in rrf_scored
        if row[2] >= min_lexical_overlap or (is_real_semantic and row[1] >= min_semantic_cosine)
    ]

    # Diversify across documents so no single long file crowds out other selected sources
    selected: list[tuple[float, DocumentRecord, DocumentChunkRecord]] = []
    per_doc_counts: dict[uuid.UUID, int] = {}
    for rrf, _vec, _lex, doc, chunk in relevant:
        if len(selected) >= top_k:
            break
        if per_doc_counts.get(doc.id, 0) >= max_per_document:
            continue
        per_doc_counts[doc.id] = per_doc_counts.get(doc.id, 0) + 1
        selected.append((rrf, doc, chunk))

    evidence: list[EvidenceChunk] = []
    for idx, (rrf, doc, chunk) in enumerate(selected, start=1):
        evidence.append(
            EvidenceChunk(
                evidence_id=f"S{idx}",
                document_id=str(doc.id),
                document_title=doc.title,
                revision_id=str(chunk.revision_id),
                chunk_id=str(chunk.id),
                page_no=chunk.page_start,
                section_path=chunk.section_path,
                text=chunk.text_content,
                score=round(rrf, 5),
            )
        )
    return RetrievalResult(
        evidence=evidence,
        candidate_count=len(candidates),
        effective_query=effective_query,
    )


def filter_verified_citations(
    cited_ids: list[str], evidence: list[EvidenceChunk]
) -> list[EvidenceChunk]:
    """Allowlist verification: drop any citation ID not present in retrieved evidence."""
    by_id = {e.evidence_id: e for e in evidence}
    verified: list[EvidenceChunk] = []
    seen: set[str] = set()
    for cid in cited_ids:
        if cid in by_id and cid not in seen:
            verified.append(by_id[cid])
            seen.add(cid)
    return verified
