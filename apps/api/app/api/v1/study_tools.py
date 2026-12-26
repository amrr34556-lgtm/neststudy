"""Phase 6 Study Tools API: Notes/Summaries, Flashcards/Review, and Server-Graded Quizzes."""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Request, status
from pydantic import BaseModel, ConfigDict, Field

from app.auth.dependencies import (
    AuthenticatedContext,
    assert_workspace_access,
    get_authenticated_context,
    get_repository,
)
from app.core.errors import AppError
from app.db.repository import StudyNestRepository
from app.rag.providers import EvidenceChunk, GenerationRequest, ProviderRouter

study_tools_router = APIRouter(tags=["study-tools"])


@dataclass
class NoteRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    created_by: uuid.UUID
    kind: Literal["personal_note", "summary"]
    title: str
    subject_id: uuid.UUID | None
    content_markdown: str
    source_document_ids: list[uuid.UUID]
    version_no: int = 1
    user_edited: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class FlashcardRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    deck_id: uuid.UUID
    front_text: str
    back_text: str
    position: int
    due_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    interval_days: float = 0.0
    ease_factor: float = 2.5
    review_count: int = 0
    lapse_count: int = 0


@dataclass
class DeckRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    created_by: uuid.UUID
    title: str
    description: str | None
    subject_id: uuid.UUID | None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class QuizOptionRecord:
    id: uuid.UUID
    option_text: str
    position: int
    is_correct: bool


@dataclass
class QuizQuestionRecord:
    id: uuid.UUID
    stem: str
    position: int
    explanation: str
    points: int
    source_document_id: uuid.UUID | None
    options: list[QuizOptionRecord]


@dataclass
class QuizRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    created_by: uuid.UUID
    title: str
    subject_id: uuid.UUID | None
    difficulty: Literal["easy", "medium", "hard"]
    version: int
    questions: list[QuizQuestionRecord]
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass
class QuizAttemptRecord:
    id: uuid.UUID
    workspace_id: uuid.UUID
    quiz_id: uuid.UUID
    quiz_version: int
    user_id: uuid.UUID
    status: Literal["in_progress", "submitted"]
    questions_snapshot: list[QuizQuestionRecord]
    answers: dict[uuid.UUID, uuid.UUID] = field(default_factory=dict)  # question_id -> option_id
    score_points: int | None = None
    max_points: int = 0
    started_at: datetime = field(default_factory=lambda: datetime.now(UTC))
    submitted_at: datetime | None = None


class StudyToolsStore:
    def __init__(self) -> None:
        self.notes: dict[uuid.UUID, NoteRecord] = {}
        self.decks: dict[uuid.UUID, DeckRecord] = {}
        self.cards: dict[uuid.UUID, FlashcardRecord] = {}
        self.review_idempotency: dict[tuple[uuid.UUID, uuid.UUID, str], FlashcardRecord] = {}
        self.review_events_count: dict[uuid.UUID, int] = {}
        self.quizzes: dict[uuid.UUID, QuizRecord] = {}
        self.attempts: dict[uuid.UUID, QuizAttemptRecord] = {}


def get_study_store(request: Request) -> StudyToolsStore:
    store: StudyToolsStore = request.app.state.study_store
    return store


# --- Schemas ---
class CreateNoteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)
    content_markdown: str = Field(default="")
    subject_id: uuid.UUID | None = None


class UpdateNoteRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str | None = Field(default=None, min_length=1, max_length=200)
    content_markdown: str | None = None
    expected_version_no: int = Field(ge=1)


class GenerateSummaryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)
    subject_id: uuid.UUID | None = None
    document_ids: list[uuid.UUID] = Field(min_length=1)


class NoteOut(BaseModel):
    id: uuid.UUID
    kind: Literal["personal_note", "summary"]
    title: str
    subject_id: uuid.UUID | None
    content_markdown: str
    source_document_ids: list[uuid.UUID]
    version_no: int
    user_edited: bool
    updated_at: datetime


class CreateDeckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=500)
    subject_id: uuid.UUID | None = None


class GenerateDeckRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)
    subject_id: uuid.UUID | None = None
    document_ids: list[uuid.UUID] = Field(min_length=1)
    card_count: int = Field(default=5, ge=1, le=30)


class CreateCardRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    front_text: str = Field(min_length=1, max_length=1000)
    back_text: str = Field(min_length=1, max_length=2000)


class ReviewCardRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    rating: Literal["again", "hard", "good", "easy"]
    idempotency_key: str = Field(min_length=1, max_length=120)


class DeckOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    subject_id: uuid.UUID | None
    card_count: int
    due_count: int


class CardOut(BaseModel):
    id: uuid.UUID
    deck_id: uuid.UUID
    front_text: str
    back_text: str
    due_at: datetime
    interval_days: float
    review_count: int


class GenerateQuizRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)
    subject_id: uuid.UUID | None = None
    document_ids: list[uuid.UUID] = Field(min_length=1)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    question_count: int = Field(default=3, ge=1, le=20)


class QuizSummaryOut(BaseModel):
    id: uuid.UUID
    title: str
    subject_id: uuid.UUID | None
    difficulty: str
    question_count: int
    created_at: datetime


class AttemptOptionOut(BaseModel):
    """Attempt view NEVER exposes is_correct before submission."""
    id: uuid.UUID
    option_text: str
    position: int


class AttemptQuestionOut(BaseModel):
    """Attempt view NEVER exposes explanation before submission."""
    id: uuid.UUID
    stem: str
    position: int
    points: int
    options: list[AttemptOptionOut]
    selected_option_id: uuid.UUID | None = None


class AttemptOut(BaseModel):
    id: uuid.UUID
    quiz_id: uuid.UUID
    status: Literal["in_progress", "submitted"]
    max_points: int
    questions: list[AttemptQuestionOut]


class SaveAnswerRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    option_id: uuid.UUID


class ResultQuestionOut(BaseModel):
    question_id: uuid.UUID
    stem: str
    selected_option_id: uuid.UUID | None
    correct_option_id: uuid.UUID
    is_correct: bool
    awarded_points: int
    max_points: int
    explanation: str
    source_document_id: uuid.UUID | None


class QuizResultOut(BaseModel):
    attempt_id: uuid.UUID
    quiz_id: uuid.UUID
    score_points: int
    max_points: int
    percentage: float
    submitted_at: datetime
    questions: list[ResultQuestionOut]


def _load_ready_chunks_for_docs(
    repo: StudyNestRepository, workspace_id: uuid.UUID, document_ids: list[uuid.UUID]
) -> list[tuple[uuid.UUID, str, str]]:
    collected: list[tuple[uuid.UUID, str, str]] = []
    for doc_id in document_ids:
        doc = repo.get_document(workspace_id, doc_id)
        if doc is None or doc.status != "ready":
            raise AppError(
                status_code=422,
                code="SOURCE_NOT_READY",
                message="All selected documents must exist in your workspace and be indexed (ready).",
            )
        for chunk in repo.get_ready_chunks(workspace_id, doc.id):
            collected.append((doc.id, doc.title, chunk.text_content))
    if not collected:
        raise AppError(
            status_code=422,
            code="INSUFFICIENT_SOURCE_CONTENT",
            message="Selected sources do not contain enough indexed text.",
        )
    return collected


# --- Notes & Summaries ---
@study_tools_router.get("/workspaces/{workspace_id}/artifacts", response_model=list[NoteOut])
async def list_notes(
    workspace_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: StudyToolsStore = Depends(get_study_store),
) -> list[NoteOut]:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    notes = [n for n in store.notes.values() if n.workspace_id == workspace_id]
    notes.sort(key=lambda n: n.updated_at, reverse=True)
    return [
        NoteOut(
            id=n.id,
            kind=n.kind,
            title=n.title,
            subject_id=n.subject_id,
            content_markdown=n.content_markdown,
            source_document_ids=n.source_document_ids,
            version_no=n.version_no,
            user_edited=n.user_edited,
            updated_at=n.updated_at,
        )
        for n in notes
    ]


@study_tools_router.post(
    "/workspaces/{workspace_id}/artifacts",
    response_model=NoteOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_note(
    workspace_id: uuid.UUID,
    body: CreateNoteRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: StudyToolsStore = Depends(get_study_store),
) -> NoteOut:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    note = NoteRecord(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        created_by=ctx.claims.user_id,
        kind="personal_note",
        title=body.title.strip(),
        subject_id=body.subject_id,
        content_markdown=body.content_markdown,
        source_document_ids=[],
        user_edited=True,
    )
    store.notes[note.id] = note
    return NoteOut(
        id=note.id,
        kind=note.kind,
        title=note.title,
        subject_id=note.subject_id,
        content_markdown=note.content_markdown,
        source_document_ids=note.source_document_ids,
        version_no=note.version_no,
        user_edited=note.user_edited,
        updated_at=note.updated_at,
    )


@study_tools_router.post(
    "/workspaces/{workspace_id}/summaries/generate",
    response_model=NoteOut,
    status_code=status.HTTP_201_CREATED,
)
async def generate_summary(
    workspace_id: uuid.UUID,
    body: GenerateSummaryRequest,
    request: Request,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: StudyToolsStore = Depends(get_study_store),
) -> NoteOut:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    chunks = _load_ready_chunks_for_docs(repo, workspace_id, body.document_ids)
    router: ProviderRouter | None = getattr(request.app.state, "provider_router", None)
    if router is not None:
        ev = [
            EvidenceChunk(
                evidence_id=f"S{idx}",
                document_id=str(doc_id),
                document_title=title,
                revision_id="active",
                chunk_id=f"c{idx}",
                page_no=idx,
                section_path=f"Excerpt {idx}",
                text=text,
                score=1.0,
            )
            for idx, (doc_id, title, text) in enumerate(chunks[:6], start=1)
        ]
        gen = router.generate(
            GenerationRequest(
                question=(
                    f"Create a clear, structured Markdown study summary titled '{body.title.strip()}' "
                    "using only the provided sources with [S#] citations."
                ),
                evidence=ev,
            )
        )
        markdown = gen.answer_markdown
    else:
        bullets = [f"- **{title}**: {text[:220].strip()}..." for _doc_id, title, text in chunks[:5]]
        markdown = "## Source-Grounded Summary\n\n" + "\n".join(bullets)
    note = NoteRecord(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        created_by=ctx.claims.user_id,
        kind="summary",
        title=body.title.strip(),
        subject_id=body.subject_id,
        content_markdown=markdown,
        source_document_ids=list(body.document_ids),
        user_edited=False,
    )
    store.notes[note.id] = note
    return NoteOut(
        id=note.id,
        kind=note.kind,
        title=note.title,
        subject_id=note.subject_id,
        content_markdown=note.content_markdown,
        source_document_ids=note.source_document_ids,
        version_no=note.version_no,
        user_edited=note.user_edited,
        updated_at=note.updated_at,
    )


@study_tools_router.patch("/artifacts/{artifact_id}", response_model=NoteOut)
async def update_note(
    artifact_id: uuid.UUID,
    body: UpdateNoteRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    store: StudyToolsStore = Depends(get_study_store),
) -> NoteOut:
    note = store.notes.get(artifact_id)
    if note is None or note.workspace_id != ctx.personal_workspace.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Note not found.")
    if body.expected_version_no != note.version_no:
        raise AppError(
            status_code=409,
            code="VERSION_CONFLICT",
            message="Note was modified in another session. Reload before saving.",
        )
    if body.title is not None:
        note.title = body.title.strip()
    if body.content_markdown is not None:
        note.content_markdown = body.content_markdown
        note.user_edited = True
    note.version_no += 1
    note.updated_at = datetime.now(UTC)
    return NoteOut(
        id=note.id,
        kind=note.kind,
        title=note.title,
        subject_id=note.subject_id,
        content_markdown=note.content_markdown,
        source_document_ids=note.source_document_ids,
        version_no=note.version_no,
        user_edited=note.user_edited,
        updated_at=note.updated_at,
    )


@study_tools_router.delete("/artifacts/{artifact_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_note(
    artifact_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    store: StudyToolsStore = Depends(get_study_store),
) -> None:
    note = store.notes.get(artifact_id)
    if note is None or note.workspace_id != ctx.personal_workspace.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Note not found.")
    del store.notes[artifact_id]


# --- Flashcards ---
def _deck_to_out(store: StudyToolsStore, deck: DeckRecord) -> DeckOut:
    now = datetime.now(UTC)
    deck_cards = [c for c in store.cards.values() if c.deck_id == deck.id]
    due = sum(1 for c in deck_cards if c.due_at <= now)
    return DeckOut(
        id=deck.id,
        title=deck.title,
        description=deck.description,
        subject_id=deck.subject_id,
        card_count=len(deck_cards),
        due_count=due,
    )


@study_tools_router.get("/workspaces/{workspace_id}/decks", response_model=list[DeckOut])
async def list_decks(
    workspace_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: StudyToolsStore = Depends(get_study_store),
) -> list[DeckOut]:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    decks = [d for d in store.decks.values() if d.workspace_id == workspace_id]
    return [_deck_to_out(store, d) for d in decks]


@study_tools_router.post(
    "/workspaces/{workspace_id}/decks",
    response_model=DeckOut,
    status_code=status.HTTP_201_CREATED,
)
async def create_deck(
    workspace_id: uuid.UUID,
    body: CreateDeckRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: StudyToolsStore = Depends(get_study_store),
) -> DeckOut:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    deck = DeckRecord(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        created_by=ctx.claims.user_id,
        title=body.title.strip(),
        description=body.description,
        subject_id=body.subject_id,
    )
    store.decks[deck.id] = deck
    return _deck_to_out(store, deck)


@study_tools_router.post(
    "/workspaces/{workspace_id}/decks/generate",
    response_model=DeckOut,
    status_code=status.HTTP_201_CREATED,
)
async def generate_deck(
    workspace_id: uuid.UUID,
    body: GenerateDeckRequest,
    request: Request,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: StudyToolsStore = Depends(get_study_store),
) -> DeckOut:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    chunks = _load_ready_chunks_for_docs(repo, workspace_id, body.document_ids)
    deck = DeckRecord(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        created_by=ctx.claims.user_id,
        title=body.title.strip(),
        description="Generated from indexed study materials",
        subject_id=body.subject_id,
    )
    store.decks[deck.id] = deck

    generated_pairs: list[tuple[str, str]] = []
    router: ProviderRouter | None = getattr(request.app.state, "provider_router", None)
    if router is not None:
        source_text = "\n\n".join(f"[{t}]: {txt[:500]}" for _, t, txt in chunks[:6])
        raw_json = router.generate_json(
            f"Generate {body.card_count} active-recall flashcards strictly from these study sources. "
            'Return a JSON array of objects with keys "front" and "back".\n\n'
            f"Sources:\n{source_text}"
        )
        if raw_json:
            try:
                parsed = json.loads(raw_json)
                if isinstance(parsed, list):
                    for item in parsed[: body.card_count]:
                        if isinstance(item, dict) and item.get("front") and item.get("back"):
                            generated_pairs.append((str(item["front"]).strip(), str(item["back"]).strip()))
            except ValueError:
                pass

    if not generated_pairs:
        for idx in range(min(body.card_count, len(chunks))):
            _doc_id, title, text = chunks[idx]
            generated_pairs.append((f"Key concept #{idx + 1} from {title}", text[:300].strip()))

    for idx, (front, back) in enumerate(generated_pairs):
        card = FlashcardRecord(
            id=uuid.uuid4(),
            workspace_id=workspace_id,
            deck_id=deck.id,
            front_text=front,
            back_text=back,
            position=idx,
        )
        store.cards[card.id] = card
    return _deck_to_out(store, deck)


@study_tools_router.post(
    "/decks/{deck_id}/cards",
    response_model=CardOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_card(
    deck_id: uuid.UUID,
    body: CreateCardRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    store: StudyToolsStore = Depends(get_study_store),
) -> CardOut:
    deck = store.decks.get(deck_id)
    if deck is None or deck.workspace_id != ctx.personal_workspace.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Deck not found.")
    pos = sum(1 for c in store.cards.values() if c.deck_id == deck_id)
    card = FlashcardRecord(
        id=uuid.uuid4(),
        workspace_id=deck.workspace_id,
        deck_id=deck.id,
        front_text=body.front_text.strip(),
        back_text=body.back_text.strip(),
        position=pos,
    )
    store.cards[card.id] = card
    return CardOut(
        id=card.id,
        deck_id=card.deck_id,
        front_text=card.front_text,
        back_text=card.back_text,
        due_at=card.due_at,
        interval_days=card.interval_days,
        review_count=card.review_count,
    )


@study_tools_router.get("/decks/{deck_id}/due", response_model=list[CardOut])
async def get_due_cards(
    deck_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    store: StudyToolsStore = Depends(get_study_store),
) -> list[CardOut]:
    deck = store.decks.get(deck_id)
    if deck is None or deck.workspace_id != ctx.personal_workspace.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Deck not found.")
    now = datetime.now(UTC)
    due = [c for c in store.cards.values() if c.deck_id == deck_id and c.due_at <= now]
    due.sort(key=lambda c: (c.due_at, c.position))
    return [
        CardOut(
            id=c.id,
            deck_id=c.deck_id,
            front_text=c.front_text,
            back_text=c.back_text,
            due_at=c.due_at,
            interval_days=c.interval_days,
            review_count=c.review_count,
        )
        for c in due
    ]


@study_tools_router.post("/cards/{card_id}/review", response_model=CardOut)
async def review_card(
    card_id: uuid.UUID,
    body: ReviewCardRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    store: StudyToolsStore = Depends(get_study_store),
) -> CardOut:
    workspace_id = ctx.personal_workspace.id
    card = store.cards.get(card_id)
    if card is None or card.workspace_id != workspace_id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Flashcard not found.")

    idem_key = (workspace_id, ctx.claims.user_id, body.idempotency_key)
    cached = store.review_idempotency.get(idem_key)
    if cached is not None:
        return CardOut(
            id=cached.id,
            deck_id=cached.deck_id,
            front_text=cached.front_text,
            back_text=cached.back_text,
            due_at=cached.due_at,
            interval_days=cached.interval_days,
            review_count=cached.review_count,
        )

    # Deterministic SM-2-style spaced scheduling
    now = datetime.now(UTC)
    if body.rating == "again":
        card.interval_days = 0.0
        card.lapse_count += 1
        card.due_at = now + timedelta(minutes=10)
    elif body.rating == "hard":
        card.interval_days = max(1.0, card.interval_days * 1.2)
        card.due_at = now + timedelta(days=card.interval_days)
    elif body.rating == "good":
        card.interval_days = 1.0 if card.interval_days < 1 else round(card.interval_days * card.ease_factor, 2)
        card.due_at = now + timedelta(days=card.interval_days)
    else:  # easy
        card.ease_factor = min(3.0, card.ease_factor + 0.15)
        card.interval_days = 4.0 if card.interval_days < 1 else round(card.interval_days * card.ease_factor * 1.3, 2)
        card.due_at = now + timedelta(days=card.interval_days)

    card.review_count += 1
    store.review_idempotency[idem_key] = card
    store.review_events_count[workspace_id] = store.review_events_count.get(workspace_id, 0) + 1

    return CardOut(
        id=card.id,
        deck_id=card.deck_id,
        front_text=card.front_text,
        back_text=card.back_text,
        due_at=card.due_at,
        interval_days=card.interval_days,
        review_count=card.review_count,
    )


# --- Quizzes ---
@study_tools_router.get("/workspaces/{workspace_id}/quizzes", response_model=list[QuizSummaryOut])
async def list_quizzes(
    workspace_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: StudyToolsStore = Depends(get_study_store),
) -> list[QuizSummaryOut]:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    quizzes = [q for q in store.quizzes.values() if q.workspace_id == workspace_id]
    return [
        QuizSummaryOut(
            id=q.id,
            title=q.title,
            subject_id=q.subject_id,
            difficulty=q.difficulty,
            question_count=len(q.questions),
            created_at=q.created_at,
        )
        for q in quizzes
    ]


@study_tools_router.post(
    "/workspaces/{workspace_id}/quizzes/generate",
    response_model=QuizSummaryOut,
    status_code=status.HTTP_201_CREATED,
)
async def generate_quiz(
    workspace_id: uuid.UUID,
    body: GenerateQuizRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    repo: StudyNestRepository = Depends(get_repository),
    store: StudyToolsStore = Depends(get_study_store),
) -> QuizSummaryOut:
    assert_workspace_access(repo, workspace_id, ctx.claims.user_id)
    chunks = _load_ready_chunks_for_docs(repo, workspace_id, body.document_ids)
    questions: list[QuizQuestionRecord] = []
    for idx in range(min(body.question_count, max(1, len(chunks)))):
        doc_id, title, text = chunks[idx % len(chunks)]
        excerpt = text[:140].strip()
        q = QuizQuestionRecord(
            id=uuid.uuid4(),
            stem=f"According to {title}, which statement best matches the indexed study passage (#{idx + 1})?",
            position=idx + 1,
            explanation=f"Supported directly by {title}: \"{excerpt}\"",
            points=1,
            source_document_id=doc_id,
            options=[
                QuizOptionRecord(id=uuid.uuid4(), option_text=excerpt, position=1, is_correct=True),
                QuizOptionRecord(
                    id=uuid.uuid4(),
                    option_text="The source explicitly states this topic is unrelated to the course.",
                    position=2,
                    is_correct=False,
                ),
                QuizOptionRecord(
                    id=uuid.uuid4(),
                    option_text="None of the indexed materials discuss this concept.",
                    position=3,
                    is_correct=False,
                ),
            ],
        )
        questions.append(q)

    quiz = QuizRecord(
        id=uuid.uuid4(),
        workspace_id=workspace_id,
        created_by=ctx.claims.user_id,
        title=body.title.strip(),
        subject_id=body.subject_id,
        difficulty=body.difficulty,
        version=1,
        questions=questions,
    )
    store.quizzes[quiz.id] = quiz
    return QuizSummaryOut(
        id=quiz.id,
        title=quiz.title,
        subject_id=quiz.subject_id,
        difficulty=quiz.difficulty,
        question_count=len(quiz.questions),
        created_at=quiz.created_at,
    )


def _attempt_to_out(attempt: QuizAttemptRecord) -> AttemptOut:
    return AttemptOut(
        id=attempt.id,
        quiz_id=attempt.quiz_id,
        status=attempt.status,
        max_points=attempt.max_points,
        questions=[
            AttemptQuestionOut(
                id=q.id,
                stem=q.stem,
                position=q.position,
                points=q.points,
                options=[
                    AttemptOptionOut(id=o.id, option_text=o.option_text, position=o.position)
                    for o in q.options
                ],
                selected_option_id=attempt.answers.get(q.id),
            )
            for q in attempt.questions_snapshot
        ],
    )


@study_tools_router.post(
    "/quizzes/{quiz_id}/attempts",
    response_model=AttemptOut,
    status_code=status.HTTP_201_CREATED,
)
async def start_quiz_attempt(
    quiz_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    store: StudyToolsStore = Depends(get_study_store),
) -> AttemptOut:
    quiz = store.quizzes.get(quiz_id)
    if quiz is None or quiz.workspace_id != ctx.personal_workspace.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Quiz not found.")
    attempt = QuizAttemptRecord(
        id=uuid.uuid4(),
        workspace_id=quiz.workspace_id,
        quiz_id=quiz.id,
        quiz_version=quiz.version,
        user_id=ctx.claims.user_id,
        status="in_progress",
        questions_snapshot=list(quiz.questions),
        max_points=sum(q.points for q in quiz.questions),
    )
    store.attempts[attempt.id] = attempt
    return _attempt_to_out(attempt)


@study_tools_router.get("/attempts/{attempt_id}", response_model=AttemptOut)
async def get_quiz_attempt(
    attempt_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    store: StudyToolsStore = Depends(get_study_store),
) -> AttemptOut:
    attempt = store.attempts.get(attempt_id)
    if attempt is None or attempt.workspace_id != ctx.personal_workspace.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Attempt not found.")
    return _attempt_to_out(attempt)


@study_tools_router.put("/attempts/{attempt_id}/answers/{question_id}", response_model=AttemptOut)
async def save_quiz_answer(
    attempt_id: uuid.UUID,
    question_id: uuid.UUID,
    body: SaveAnswerRequest,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    store: StudyToolsStore = Depends(get_study_store),
) -> AttemptOut:
    attempt = store.attempts.get(attempt_id)
    if attempt is None or attempt.workspace_id != ctx.personal_workspace.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Attempt not found.")
    if attempt.status == "submitted":
        raise AppError(status_code=409, code="ATTEMPT_ALREADY_SUBMITTED", message="Attempt is already submitted.")

    question = next((q for q in attempt.questions_snapshot if q.id == question_id), None)
    if question is None:
        raise AppError(status_code=404, code="NOT_FOUND", message="Question not found in attempt.")
    if not any(o.id == body.option_id for o in question.options):
        raise AppError(status_code=422, code="INVALID_OPTION", message="Option does not belong to question.")

    attempt.answers[question_id] = body.option_id
    return _attempt_to_out(attempt)


def _attempt_to_result(attempt: QuizAttemptRecord) -> QuizResultOut:
    items: list[ResultQuestionOut] = []
    for q in attempt.questions_snapshot:
        selected = attempt.answers.get(q.id)
        correct_opt = next(o for o in q.options if o.is_correct)
        is_right = selected == correct_opt.id
        items.append(
            ResultQuestionOut(
                question_id=q.id,
                stem=q.stem,
                selected_option_id=selected,
                correct_option_id=correct_opt.id,
                is_correct=is_right,
                awarded_points=q.points if is_right else 0,
                max_points=q.points,
                explanation=q.explanation,
                source_document_id=q.source_document_id,
            )
        )
    earned = attempt.score_points or 0
    pct = round((earned / attempt.max_points) * 100.0, 1) if attempt.max_points > 0 else 0.0
    return QuizResultOut(
        attempt_id=attempt.id,
        quiz_id=attempt.quiz_id,
        score_points=earned,
        max_points=attempt.max_points,
        percentage=pct,
        submitted_at=attempt.submitted_at or datetime.now(UTC),
        questions=items,
    )


@study_tools_router.post("/attempts/{attempt_id}/submit", response_model=QuizResultOut)
async def submit_quiz_attempt(
    attempt_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    store: StudyToolsStore = Depends(get_study_store),
) -> QuizResultOut:
    attempt = store.attempts.get(attempt_id)
    if attempt is None or attempt.workspace_id != ctx.personal_workspace.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Attempt not found.")

    if attempt.status == "submitted":
        return _attempt_to_result(attempt)

    earned = 0
    for q in attempt.questions_snapshot:
        selected = attempt.answers.get(q.id)
        correct_opt = next(o for o in q.options if o.is_correct)
        if selected == correct_opt.id:
            earned += q.points

    attempt.score_points = earned
    attempt.status = "submitted"
    attempt.submitted_at = datetime.now(UTC)
    return _attempt_to_result(attempt)


@study_tools_router.get("/attempts/{attempt_id}/results", response_model=QuizResultOut)
async def get_quiz_results(
    attempt_id: uuid.UUID,
    ctx: AuthenticatedContext = Depends(get_authenticated_context),
    store: StudyToolsStore = Depends(get_study_store),
) -> QuizResultOut:
    attempt = store.attempts.get(attempt_id)
    if attempt is None or attempt.workspace_id != ctx.personal_workspace.id:
        raise AppError(status_code=404, code="NOT_FOUND", message="Attempt not found.")
    if attempt.status != "submitted":
        raise AppError(
            status_code=409,
            code="ATTEMPT_NOT_SUBMITTED",
            message="Submit the quiz before viewing results and explanations.",
        )
    return _attempt_to_result(attempt)
