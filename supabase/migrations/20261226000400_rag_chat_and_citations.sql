-- =============================================================================
-- Migration: 20261226000400_rag_chat_and_citations.sql
-- Purpose:   Model runs, conversations, conversation sources, messages,
--            retrieval runs/hits, verified citations, chat feedback, and RLS.
-- Rollback:  Additive migration. Forward-fix preferred.
-- =============================================================================

create table if not exists public.model_runs (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  requested_by uuid not null references auth.users(id),
  operation text not null,
  provider text not null,
  model_identifier text not null,
  prompt_version text not null default 'v1',
  embedding_profile_id uuid references public.embedding_profiles(id),
  status text not null check (status in ('running', 'succeeded', 'failed', 'canceled')),
  input_tokens int,
  output_tokens int,
  provider_request_id text,
  latency_ms int,
  estimated_cost_microunits bigint,
  error_code text,
  created_at timestamptz not null default now(),
  unique (workspace_id, id)
);

create index if not exists model_runs_workspace_created_idx
  on public.model_runs (workspace_id, created_at desc);

create table if not exists public.conversations (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  created_by uuid not null references auth.users(id),
  title text not null default 'New Study Chat',
  scope_type text not null default 'workspace' check (scope_type in ('workspace', 'subject', 'documents')),
  subject_id uuid,
  settings jsonb not null default '{}'::jsonb,
  last_message_at timestamptz not null default now(),
  archived_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, subject_id) references public.subjects(workspace_id, id) on delete set null
);

create index if not exists conversations_workspace_user_last_idx
  on public.conversations (workspace_id, created_by, last_message_at desc);

create table if not exists public.conversation_sources (
  workspace_id uuid not null,
  conversation_id uuid not null,
  document_id uuid not null,
  revision_id uuid,
  created_at timestamptz not null default now(),
  primary key (workspace_id, conversation_id, document_id),
  foreign key (workspace_id, conversation_id) references public.conversations(workspace_id, id) on delete cascade,
  foreign key (workspace_id, document_id) references public.documents(workspace_id, id) on delete cascade
);

create table if not exists public.messages (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  conversation_id uuid not null,
  role text not null check (role in ('user', 'assistant', 'system')),
  body_markdown text not null,
  status text not null default 'completed' check (status in ('streaming', 'completed', 'failed', 'canceled')),
  request_id uuid,
  parent_message_id uuid,
  model_run_id uuid,
  feedback_state text check (feedback_state in ('up', 'down')),
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, conversation_id) references public.conversations(workspace_id, id) on delete cascade,
  foreign key (workspace_id, model_run_id) references public.model_runs(workspace_id, id) on delete set null
);

create index if not exists messages_conversation_created_idx
  on public.messages (workspace_id, conversation_id, created_at, id);

create table if not exists public.retrieval_runs (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  model_run_id uuid not null,
  query_sha256 text not null,
  profile_id uuid references public.embedding_profiles(id),
  scope_json jsonb not null default '{}'::jsonb,
  retrieval_config_version text not null default 'v1',
  candidate_count int not null default 0,
  selected_count int not null default 0,
  status text not null default 'completed',
  created_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, model_run_id) references public.model_runs(workspace_id, id) on delete cascade
);

create table if not exists public.retrieval_hits (
  workspace_id uuid not null,
  retrieval_run_id uuid not null,
  chunk_id uuid not null,
  rank int not null,
  vector_score real,
  lexical_score real,
  rerank_score real,
  selected boolean not null default false,
  primary key (workspace_id, retrieval_run_id, chunk_id),
  foreign key (workspace_id, retrieval_run_id) references public.retrieval_runs(workspace_id, id) on delete cascade,
  foreign key (workspace_id, chunk_id) references public.document_chunks(workspace_id, id) on delete cascade
);

create table if not exists public.citations (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  message_id uuid,
  artifact_id uuid,
  ordinal int not null check (ordinal >= 1),
  document_id uuid,
  revision_id uuid,
  chunk_id uuid,
  locator jsonb not null default '{}'::jsonb,
  quoted_excerpt text,
  excerpt_sha256 text,
  verified boolean not null default true,
  unavailable_at timestamptz,
  created_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, message_id) references public.messages(workspace_id, id) on delete cascade,
  foreign key (workspace_id, document_id) references public.documents(workspace_id, id) on delete set null
);

create index if not exists citations_message_idx on public.citations (workspace_id, message_id, ordinal);

create table if not exists public.chat_feedback (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  message_id uuid not null,
  user_id uuid not null references auth.users(id),
  vote text not null check (vote in ('up', 'down')),
  reason_code text,
  comment text,
  created_at timestamptz not null default now(),
  unique (workspace_id, message_id, user_id),
  foreign key (workspace_id, message_id) references public.messages(workspace_id, id) on delete cascade
);

-- RLS Policies
alter table public.model_runs enable row level security;
alter table public.conversations enable row level security;
alter table public.conversation_sources enable row level security;
alter table public.messages enable row level security;
alter table public.retrieval_runs enable row level security;
alter table public.retrieval_hits enable row level security;
alter table public.citations enable row level security;
alter table public.chat_feedback enable row level security;

revoke all on public.model_runs, public.retrieval_runs, public.retrieval_hits from anon, authenticated;

revoke all on public.conversations from anon, authenticated;
grant select, insert, delete on public.conversations to authenticated;
grant update (title, archived_at, settings) on public.conversations to authenticated;
drop policy if exists conversations_member_all on public.conversations;
create policy conversations_member_all on public.conversations
  for all to authenticated
  using (app_private.is_active_member(workspace_id))
  with check (app_private.is_active_member(workspace_id) and created_by = auth.uid());

revoke all on public.conversation_sources from anon, authenticated;
grant select on public.conversation_sources to authenticated;
drop policy if exists conversation_sources_select on public.conversation_sources;
create policy conversation_sources_select on public.conversation_sources
  for select to authenticated using (app_private.is_active_member(workspace_id));

revoke all on public.messages from anon, authenticated;
grant select on public.messages to authenticated;
drop policy if exists messages_select on public.messages;
create policy messages_select on public.messages
  for select to authenticated using (app_private.is_active_member(workspace_id));

revoke all on public.citations from anon, authenticated;
grant select on public.citations to authenticated;
drop policy if exists citations_select on public.citations;
create policy citations_select on public.citations
  for select to authenticated using (app_private.is_active_member(workspace_id));

revoke all on public.chat_feedback from anon, authenticated;
grant select, insert, update on public.chat_feedback to authenticated;
drop policy if exists chat_feedback_self on public.chat_feedback;
create policy chat_feedback_self on public.chat_feedback
  for all to authenticated
  using (app_private.is_active_member(workspace_id) and user_id = auth.uid())
  with check (app_private.is_active_member(workspace_id) and user_id = auth.uid());
