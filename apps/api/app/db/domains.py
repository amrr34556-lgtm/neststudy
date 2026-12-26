"""Version-one persisted aggregates. Persist data only, never clients, locks or credentials."""

from collections.abc import Iterator
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from starlette.datastructures import State

from app.api.v1.chat import ConversationRecord, MessageRecord
from app.api.v1.planner import DeletionRequestRecord, TaskRecord
from app.api.v1.study_tools import DeckRecord, FlashcardRecord, NoteRecord, QuizAttemptRecord, QuizRecord
from app.integrations.billing import InvoiceRecord, SubscriptionRecord
from app.services.quotas import QuotaBucket, QuotaReservation


class Aggregate(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Chat(Aggregate):
    conversations: list[ConversationRecord]
    messages: list[MessageRecord]
    replies: list[tuple[UUID, str, UUID, UUID]]


class Study(Aggregate):
    notes: list[NoteRecord]
    decks: list[DeckRecord]
    cards: list[FlashcardRecord]
    reviews: list[tuple[UUID, str, FlashcardRecord]]
    review_count: int
    quizzes: list[QuizRecord]
    attempts: list[QuizAttemptRecord]


class Planner(Aggregate):
    tasks: list[TaskRecord]
    requests: list[DeletionRequestRecord]


class Billing(Aggregate):
    subscription: SubscriptionRecord | None
    invoices: list[InvoiceRecord]
    events: list[tuple[str, str]]
    plan: str
    buckets: list[QuotaBucket]
    reservations: list[QuotaReservation]


def restore(state: State, wid: UUID, name: str, data: dict[str, Any]) -> None:
    if name == "chat":
        chat = Chat.model_validate(data)
        c = state.chat_store
        c.conversations = {row.id: row for row in chat.conversations}
        for msg in chat.messages:
            c.messages.setdefault(msg.conversation_id, []).append(msg)
            c.message_by_id[msg.id] = msg
            for citation in msg.citations:
                c.citations_by_id[citation.id] = citation
        for cid, key, first, second in chat.replies:
            c.idempotent_replies[wid, cid, key] = c.message_by_id[first], c.message_by_id[second]
    elif name == "study":
        study = Study.model_validate(data)
        s = state.study_store
        for field in ("notes", "decks", "cards", "quizzes", "attempts"):
            setattr(s, field, {row.id: row for row in getattr(study, field)})
        s.review_events_count[wid] = study.review_count
        for user_id, key, card in study.reviews:
            s.review_idempotency[wid, user_id, key] = card
    elif name == "planner":
        planner = Planner.model_validate(data)
        state.planner_store.tasks = {t.id: t for t in planner.tasks}
        state.planner_store.privacy_requests = {r.id: r for r in planner.requests}
    elif name == "billing":
        billing = Billing.model_validate(data)
        b, q = state.billing_adapter, state.quota_service
        if billing.subscription:
            b._subscriptions[wid] = billing.subscription
        b._invoices[wid] = billing.invoices
        b._processed_events.update(billing.events)
        q._workspace_plans[wid] = billing.plan
        for bucket in billing.buckets:
            q._buckets[wid, bucket.metric] = bucket
        for reservation in billing.reservations:
            q._reservations[wid, reservation.operation_id] = reservation


def snapshot(state: State, wid: UUID, *, billing_only: bool = False) -> Iterator[tuple[str, Aggregate]]:
    b, q = state.billing_adapter, state.quota_service
    yield (
        "billing",
        Billing(
            subscription=b._subscriptions.get(wid),
            invoices=b._invoices.get(wid, []),
            events=sorted(b._processed_events) if not billing_only else [],
            plan=q.get_plan_code(wid),
            buckets=[v for (w, _), v in q._buckets.items() if w == wid],
            reservations=[v for (w, _), v in q._reservations.items() if w == wid],
        ),
    )
    if billing_only:
        return
    c, s, p = state.chat_store, state.study_store, state.planner_store
    yield (
        "chat",
        Chat(
            conversations=list(c.conversations.values()),
            messages=[m for group in c.messages.values() for m in group],
            replies=[
                (cid, key, u.id, a.id)
                for (_, cid, key), (u, a) in c.idempotent_replies.items()
                if cid in c.conversations
            ],
        ),
    )
    yield (
        "study",
        Study(
            notes=list(s.notes.values()),
            decks=list(s.decks.values()),
            cards=list(s.cards.values()),
            reviews=[(cid, key, card) for (_, cid, key), card in s.review_idempotency.items()],
            review_count=s.review_events_count.get(wid, 0),
            quizzes=list(s.quizzes.values()),
            attempts=list(s.attempts.values()),
        ),
    )
    yield "planner", Planner(tasks=list(p.tasks.values()), requests=list(p.privacy_requests.values()))
