"""Phase 5 RAG Chat, conversations, verified citations, and feedback APIs (/api/v1)."""

from __future__ import annotations

import json
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Header, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from app.auth.dependencies import (
    AuthenticatedContext,
    assert_workspace_access,
    get_authenticated_context,
    get_repository,
)
from app.core.config import Settings
from app.core.errors import AppError
from app.db.repository import StudyNestRepository
from app.rag.embeddings import EmbeddingProvider
from app.rag.providers import GenerationRequest, ProviderRouter
from app.rag.retrieval import filter_verified_citations, retrieve_scoped_evidence
from app.services.quotas import QuotaService

chat_router = APIRouter(tags=["chat"])


@dataclass
class CitationRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    message_id: uuid.UUID
    ordinal: int
    evidence_id: str
    document_id: uuid.UUID
    document_title: str
    revision_id: uuid.UUID
    chunk_id: uuid.UUID
    page_no: int | None
    section_path: str | None
    quoted_excerpt: str


@dataclass
class MessageRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    conversation_id: uuid.UUID
    role: Literal["user", "assistant"]
    body_markdown: str
    status: Literal["completed", "failed", "canceled"]
    provider: str | None = None
    model_identifier: str | None = None
    fallback_used: bool = False
    citations: list[CitationRecord] = field(default_factory=list)
    feedback_vote: Literal["up", "down"] | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class ConversationRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    created_by: uuid.UUID
    title: str
    scope_type: Literal["workspace", "subject", "documents"]
    subject_id: uuid.UUID | None
    document_ids: list[uuid.UUID]
    created_at: datetime
    last_message_at: datetime


class ChatStore:
    """Tenant-scoped conversation, message, and citation store."""

    def __init__(self) -> None:
        self.conversations: dict[uuid.UUID, ConversationRecord] = {}
        self.messages: dict[uuid.UUID, list[MessageRecord]] = {}
        self.message_by_id: dict[uuid.UUID, MessageRecord] = {}
        self.citations_by_id: dict[uuid.UUID, CitationRecord] = {}
        self.idempotent_replies: dict[tuple[uuid.UUID, uuid.UUID, str], tuple[MessageRecord, MessageRecord]] = {}


def get_chat_store(request: Request) -> ChatStore:
    store: ChatStore = request.state.services.chat_store
    return store


def get_provider_router(request: Request) -> ProviderRouter:
    router: ProviderRouter = request.app.state.provider_router
    return router


def get_quota_service(request: Request) -> QuotaService:
    quotas: QuotaService = request.state.services.quota_service
    return quotas


class CreateConversationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(default="New Study Chat", min_length=1, max_length=200)
    scope_type: Literal["workspace", "subject", "documents"] = "workspace"
    subject_id: uuid.UUID | None = None
    document_ids: list[uuid.UUID] = Field(default_factory=list)


class ConversationOut(BaseModel):
    id: uuid.UUID
    workspace_id: uuid.UUID
    title: str
    scope_type: Literal["workspace", "subject", "documents"]
    subject_id: uuid.UUID | None
    document_ids: list[uuid.UUID]
    created_at: datetime
    last_message_at: datetime


class CitationOut(BaseModel):
    id: uuid.UUID
    ordinal: int
    evidence_id: str
    document_id: uuid.UUID
    document_title: str
    page_no: int | None
    section_path: str | None
    quoted_excerpt: str
    source_unavailable: bool = False


class MessageOut(BaseModel):
    id: uuid.UUID
    conversation_id: uuid.UUID
    role: Literal["user", "assistant"]
    body_markdown: str
    status: str
    provider: str | None
    model_identifier: str | None
    fallback_used: bool
    citations: list[CitationOut]
    feedback_vote: Literal["up", "down"] | None
    created_at: datetime


class SendMessageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    content: str = Field(min_length=1, max_length=4000)


class SendMessageResponse(BaseModel):
    user_message: MessageOut
    assistant_message: MessageOut
    insufficient_evidence: bool


class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    vote: Literal["up", "down"]


def _msg_to_out(repo: StudyNestRepository, workspace_id: uuid.UUID, msg: MessageRecord) -> MessageOut:
    cits: list[CitationOut] = []
    for c in msg.citations:
        doc = repo.get_document(workspace_id, c.document_id)
        unavailable = doc is None
        cits.append(
            CitationOut(
                id=c.id,
                ordinal=c.ordinal,
                evidence_id=c.evidence_id,
                document_id=c.document_id,
                document_title="Source unavailable" if unavailable else c.document_title,
                page_no=None if unavailable else c.page_no,
                section_path=None if unavailable else c.section_path,
                quoted_excerpt=("[Source was deleted or revoked]" if unavailable else c.quoted_excerpt),
                source_unavailable=unavailable,
            )
        )
    return MessageOut(
        id=msg.id,
        conversation_id=msg.conversation_id,
        role=msg.role,
        body_markdown=msg.body_markdown,
        status=msg.status,
        provider=msg.provider,
        model_identifier=msg.model_identifier,
        fallback_used=msg.fallback_used,
        citations=cits,
        feedback_vote=msg.feedback_vote,
        created_at=msg.created_at,
    )


@chat_router.get("/workspaces/{workspace_id}/conversations", response_model=list[ConversationOut])
async def list_conversations(
    workspace_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: ChatStore = Depends(get_chat_store),
) -> list[ConversationOut]:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    convs = [c for c in store.conversations.values() if c.workspace_id == workspace_id]
    convs.sort(key=lambda c: c.last_message_at, reverse=True)
    return [
        ConversationOut(
            id=c.id,
            workspace_id=c.workspace_id,
            title=c.title,
            scope_type=c.scope_type,
            subject_id=c.subject_id,
            document_ids=c.document_ids,
            created_at=c.created_at,
            last_message_at=c.last_message_at,
        )
        for c in convs
    ]


@chat_router.post(
    "/workspaces/{workspace_id}/conversations",
    response_model=ConversationOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    workspace_id: uuid.UUID,
    body: CreateConversationRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: ChatStore = Depends(get_chat_store),
) -> ConversationOut:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    if body.subject_id is not None and repo.get_subject(workspace_id, body.subject_id) is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Subject not found.")
    for doc_id in body.document_ids:
        if repo.get_document(workspace_id, doc_id) is None:
            raise AppError(status_code=404, code="NOT_FOUND", message="Selected document not found.")

    now = datetime.now(UTC)
    conv = ConversationRecord(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        created_by=ctx.claims.user_id,
        title=body.title.strip(),
        scope_type=body.scope_type,
        subject_id=body.subject_id,
        document_ids=list(body.document_ids),
        created_at=now,
        last_message_at=now,
    )
    store.conversations[conv.id] = conv
    store.messages[conv.id] = []
    return ConversationOut(
        id=conv.id,
        workspace_id=conv.workspace_id,
        title=conv.title,
        scope_type=conv.scope_type,
        subject_id=conv.subject_id,
        document_ids=conv.document_ids,
        created_at=conv.created_at,
        last_message_at=conv.last_message_at,
    )


@chat_router.get("/conversations/{conversation_id}/messages", response_model=list[MessageOut])
async def list_messages(
    conversation_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: ChatStore = Depends(get_chat_store),
) -> list[MessageOut]:
    workspace_id = ctx.personal_workspace.id
    conv = store.conversations.get(conversation_id)
    if conv is None or conv.workspace_id != workspace_id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Conversation not found.")
    return [_msg_to_out(repo, workspace_id, m) for m in store.messages.get(conversation_id, [])]


@chat_router.post(
    "/conversations/{conversation_id}/messages",
    response_model=SendMessageResponse,
    status_code=status.HTTP_201_CREATED,
)
async def send_message(
    conversation_id: uuid.UUID,
    body: SendMessageRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: ChatStore = Depends(get_chat_store),
    router: ProviderRouter = Depends(get_provider_router),
    quotas: QuotaService = Depends(get_quota_service),
) -> SendMessageResponse:
    workspace_id = ctx.personal_workspace.id
    conv = store.conversations.get(conversation_id)
    if conv is None or conv.workspace_id != workspace_id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Conversation not found.")

    idem = idempotency_key.strip() if idempotency_key and idempotency_key.strip() else None
    if idem:
        cached = store.idempotent_replies.get((workspace_id, conversation_id, idem))
        if cached is not None:
            u_msg, a_msg = cached
            return SendMessageResponse(
                user_message=_msg_to_out(repo, workspace_id, u_msg),
                assistant_message=_msg_to_out(repo, workspace_id, a_msg),
                insufficient_evidence=len(a_msg.citations) == 0,
            )

    op_id = f"chat:{conversation_id}:{idem or uuid.uuid4()}"
    quotas.reserve(
        workspace_id=workspace_id,
        metric="ai_questions_monthly",
        amount=1,
        operation_id=op_id,
    )

    settings: Settings = request.app.state.settings
    embedder: EmbeddingProvider = request.app.state.embedder
    recent_user_queries = [m.body_markdown for m in store.messages.get(conversation_id, []) if m.role == "user"][-3:]

    try:
        retrieval = await run_in_threadpool(
            retrieve_scoped_evidence,
            repo=repo,
            embedder=embedder,
            workspace_id=workspace_id,
            query=body.content,
            profile_key=settings.embedding_profile,
            subject_id=conv.subject_id if conv.scope_type == "subject" else None,
            document_ids=conv.document_ids if conv.scope_type == "documents" else None,
            recent_user_queries=recent_user_queries,
        )

        gen = await run_in_threadpool(
            router.generate,
            GenerationRequest(
                question=body.content,
                evidence=retrieval.evidence,
            ),
        )
        verified_chunks = filter_verified_citations(gen.cited_evidence_ids, retrieval.evidence)

        now = datetime.now(UTC)
        user_msg = MessageRecord(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            role="user",
            body_markdown=body.content.strip(),
            status="completed",
            created_at=now,
        )
        assistant_msg_id = uuid.uuid4()
        citations: list[CitationRecord] = []
        for idx, ev in enumerate(verified_chunks, start=1):
            cit = CitationRecord(
                id=uuid.uuid4(),
                workspace_id=workspace_id,
                message_id=assistant_msg_id,
                ordinal=idx,
                evidence_id=ev.evidence_id,
                document_id=uuid.UUID(ev.document_id),
                document_title=ev.document_title,
                revision_id=uuid.UUID(ev.revision_id),
                chunk_id=uuid.UUID(ev.chunk_id),
                page_no=ev.page_no,
                section_path=ev.section_path,
                quoted_excerpt=ev.text[:320],
            )
            citations.append(cit)
            store.citations_by_id[cit.id] = cit

        assistant_msg = MessageRecord(
            id=assistant_msg_id,
            workspace_id=workspace_id,
            conversation_id=conversation_id,
            role="assistant",
            body_markdown=gen.answer_markdown,
            status="completed",
            provider=gen.provider,
            model_identifier=gen.model_identifier,
            fallback_used=gen.fallback_used,
            citations=citations,
            created_at=datetime.now(UTC),
        )

        store.messages.setdefault(conversation_id, []).extend([user_msg, assistant_msg])
        store.message_by_id[user_msg.id] = user_msg
        store.message_by_id[assistant_msg.id] = assistant_msg
        conv.last_message_at = assistant_msg.created_at
        if idem:
            store.idempotent_replies[(workspace_id, conversation_id, idem)] = (user_msg, assistant_msg)

        quotas.commit(workspace_id, op_id, actual_amount=1)
        return SendMessageResponse(
            user_message=_msg_to_out(repo, workspace_id, user_msg),
            assistant_message=_msg_to_out(repo, workspace_id, assistant_msg),
            insufficient_evidence=len(citations) == 0,
        )
    except Exception:
        quotas.release(workspace_id, op_id)
        raise


@chat_router.post("/messages/{message_id}/feedback", response_model=MessageOut)
async def submit_feedback(
    message_id: uuid.UUID,
    body: FeedbackRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: ChatStore = Depends(get_chat_store),
) -> MessageOut:
    workspace_id = ctx.personal_workspace.id
    msg = store.message_by_id.get(message_id)
    if msg is None or msg.workspace_id != workspace_id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Message not found.")
    msg.feedback_vote = body.vote
    return _msg_to_out(repo, workspace_id, msg)


@chat_router.get("/citations/{citation_id}/source", response_model=CitationOut)
async def get_citation_source(
    citation_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: ChatStore = Depends(get_chat_store),
) -> CitationOut:
    workspace_id = ctx.personal_workspace.id
    cit = store.citations_by_id.get(citation_id)
    if cit is None or cit.workspace_id != workspace_id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Citation not found.")
    doc = repo.get_document(workspace_id, cit.document_id)
    unavailable = doc is None
    return CitationOut(
        id=cit.id,
        ordinal=cit.ordinal,
        evidence_id=cit.evidence_id,
        document_id=cit.document_id,
        document_title="Source unavailable" if unavailable else cit.document_title,
        page_no=None if unavailable else cit.page_no,
        section_path=None if unavailable else cit.section_path,
        quoted_excerpt="[Source was deleted or revoked]" if unavailable else cit.quoted_excerpt,
        source_unavailable=unavailable,
    )


@chat_router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    store: ChatStore = Depends(get_chat_store),
) -> None:
    conv = store.conversations.get(conversation_id)
    if conv is None or conv.workspace_id != ctx.personal_workspace.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Conversation not found.")
    del store.conversations[conversation_id]
    store.messages.pop(conversation_id, None)


@chat_router.post("/conversations/{conversation_id}/messages/stream")
async def stream_message(
    conversation_id: uuid.UUID,
    body: SendMessageRequest,
    request: Request,
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: ChatStore = Depends(get_chat_store),
    router: ProviderRouter = Depends(get_provider_router),
    quotas: QuotaService = Depends(get_quota_service),
) -> StreamingResponse:
    """Server-Sent Events (SSE) grounded answer stream with verified final citations."""
    result = await send_message(
        conversation_id=conversation_id,
        body=body,
        request=request,
        idempotency_key=idempotency_key,
        ctx=ctx,
        repo=repo,
        store=store,
        router=router,
        quotas=quotas,
    )

    def _event_stream() -> Iterator[str]:
        words = result.assistant_message.body_markdown.split(" ")
        chunk_size = 6
        for i in range(0, len(words), chunk_size):
            piece = " ".join(words[i : i + chunk_size])
            if i + chunk_size < len(words):
                piece += " "
            yield f"event: delta\ndata: {json.dumps({'text': piece})}\n\n"
        yield f"event: done\ndata: {result.model_dump_json()}\n\n"

    return StreamingResponse(
        _event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
