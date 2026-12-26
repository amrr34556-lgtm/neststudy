-- =============================================================================
-- Migration: 20261226000700_gemini_embeddings_and_triggers.sql
-- Purpose:   Add Gemini embedding profile (e002_gemini, 768 dims) with separate
--            fixed-dimension pgvector relation + HNSW index, and attach
--            missing updated_at triggers to Phase 5-8 tables.
-- Rollback:  Additive migration. Forward-fix preferred.
-- =============================================================================

insert into public.embedding_profiles (
  id, provider, model_identifier, model_revision, dimensions, metric, normalized, physical_relation_key, status
)
values (
  '00000000-0000-0000-0000-000000000002'::uuid,
  'gemini',
  'gemini-embedding-001',
  'v1',
  768,
  'cosine',
  true,
  'chunk_embeddings_e002_gemini',
  'active'
)
on conflict (id) do nothing;

create table if not exists public.chunk_embeddings_e002_gemini (
  workspace_id uuid not null,
  chunk_id uuid not null,
  profile_id uuid not null references public.embedding_profiles(id),
  embedding extensions.vector(768) not null,
  input_sha256 text not null,
  embedded_at timestamptz not null default now(),
  primary key (workspace_id, chunk_id),
  foreign key (workspace_id, chunk_id) references public.document_chunks(workspace_id, id) on delete cascade,
  check (profile_id = '00000000-0000-0000-0000-000000000002'::uuid)
);

create index if not exists chunk_e002_gemini_hnsw_cosine_idx
  on public.chunk_embeddings_e002_gemini using hnsw (embedding extensions.vector_cosine_ops);

alter table public.chunk_embeddings_e002_gemini enable row level security;
revoke all on public.chunk_embeddings_e002_gemini from anon, authenticated;

-- Attach missing updated_at triggers on Phase 5-8 tables
drop trigger if exists trg_conversations_updated_at on public.conversations;
create trigger trg_conversations_updated_at
  before update on public.conversations
  for each row execute function app_private.set_updated_at();

drop trigger if exists trg_study_artifacts_updated_at on public.study_artifacts;
create trigger trg_study_artifacts_updated_at
  before update on public.study_artifacts
  for each row execute function app_private.set_updated_at();

drop trigger if exists trg_notes_updated_at on public.notes;
create trigger trg_notes_updated_at
  before update on public.notes
  for each row execute function app_private.set_updated_at();

drop trigger if exists trg_flashcards_updated_at on public.flashcards;
create trigger trg_flashcards_updated_at
  before update on public.flashcards
  for each row execute function app_private.set_updated_at();

drop trigger if exists trg_study_tasks_updated_at on public.study_tasks;
create trigger trg_study_tasks_updated_at
  before update on public.study_tasks
  for each row execute function app_private.set_updated_at();

drop trigger if exists trg_subscriptions_updated_at on public.subscriptions;
create trigger trg_subscriptions_updated_at
  before update on public.subscriptions
  for each row execute function app_private.set_updated_at();

drop trigger if exists trg_support_tickets_updated_at on public.support_tickets;
create trigger trg_support_tickets_updated_at
  before update on public.support_tickets
  for each row execute function app_private.set_updated_at();
