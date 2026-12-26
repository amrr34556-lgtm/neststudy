"""Tenant-scoped hybrid vector + lexical retrieval and citation allowlist verification."""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass

from app.db.models import DocumentChunkRecord, DocumentRecord
from app.db.repository import StudyNestRepository
from app.rag.embeddings import EMBEDDING_PROFILE_REGISTRY, EmbeddingProvider
from app.rag.providers import EvidenceChunk


def _tokenize(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]{2,}", text.lower()) if len(t) >= 2}


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    if len(a) != len(b) or not a:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(y * y for y in b)) or 1.0
    return dot / (na * nb)


@dataclass(frozen=True)
class RetrievalResult:
    evidence: list[EvidenceChunk]
    candidate_count: int


def retrieve_scoped_evidence(
    *,
    repo: StudyNestRepository,
    embedder: EmbeddingProvider,
    workspace_id: uuid.UUID,
    query: str,
    profile_key: str,
    subject_id: uuid.UUID | None = None,
    document_ids: list[uuid.UUID] | None = None,
    top_k: int = 5,
    min_lexical_overlap: float = 0.08,
) -> RetrievalResult:
    """Retrieve relevant chunks strictly within workspace_id and ready revisions."""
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
        return RetrievalResult(evidence=[], candidate_count=0)

    profile = EMBEDDING_PROFILE_REGISTRY.get(profile_key) or EMBEDDING_PROFILE_REGISTRY["e001"]
    q_vec = embedder.embed_batch([query], profile)[0]
    q_tokens = _tokenize(query)

    scored: list[tuple[float, float, DocumentRecord, DocumentChunkRecord]] = []
    for doc in scoped_docs:
        if doc.active_revision_id is None:
            continue
        chunks = repo.get_ready_chunks(workspace_id, doc.id)
        embs = {e.chunk_id: e for e in repo.get_chunk_embeddings(doc.active_revision_id, profile.profile_key)}
        for chunk in chunks:
            c_tokens = _tokenize(chunk.text_content)
            overlap = (len(q_tokens & c_tokens) / max(1, len(q_tokens))) if q_tokens else 0.0
            emb = embs.get(chunk.id)
            vec_score = _cosine_similarity(q_vec, emb.vector) if emb is not None else 0.0
            combined = 0.7 * overlap + 0.3 * max(0.0, vec_score)
            scored.append((combined, overlap, doc, chunk))

    if not scored:
        return RetrievalResult(evidence=[], candidate_count=0)

    scored.sort(key=lambda row: row[0], reverse=True)
    # Require meaningful lexical/semantic support so out-of-corpus queries abstain honestly
    relevant = [row for row in scored if row[1] >= min_lexical_overlap][:top_k]

    evidence: list[EvidenceChunk] = []
    for idx, (combined, _overlap, doc, chunk) in enumerate(relevant, start=1):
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
                score=round(combined, 4),
            )
        )
    return RetrievalResult(evidence=evidence, candidate_count=len(scored))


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
