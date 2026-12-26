-- =============================================================================
-- Migration: 20261226000300_documents_ingestion_and_pgvector.sql
-- Purpose:   Private document library, revisions, extracted pages, chunks with
--            lexical tsvector index, upload sessions, durable ingestion jobs,
--            job outbox, embedding profile registry, fixed-dimension pgvector
--            relation (chunk_embeddings_e001), RLS, and private bucket policy.
-- Rollback:  Additive migration. Forward-fix preferred; on empty dev DB drop
--            tables in reverse dependency order.
-- =============================================================================

create table if not exists public.documents (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  subject_id uuid,
  folder_id uuid,
  title text not null check (char_length(trim(title)) between 1 and 255),
  source_kind text not null,
  created_by uuid not null references auth.users(id),
  active_revision_id uuid,
  status text not null default 'queued'
    check (status in (
      'draft', 'uploading', 'queued', 'validating', 'extracting',
      'chunking', 'embedding', 'verifying', 'ready', 'failed', 'deleting', 'deleted'
    )),
  deleted_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, subject_id) references public.subjects(workspace_id, id) on delete set null,
  foreign key (workspace_id, folder_id) references public.folders(workspace_id, id) on delete set null
);

create index if not exists documents_workspace_status_created_idx
  on public.documents (workspace_id, status, created_at desc);
create index if not exists documents_workspace_subject_idx
  on public.documents (workspace_id, subject_id);

drop trigger if exists trg_documents_updated_at on public.documents;
create trigger trg_documents_updated_at
  before update on public.documents
  for each row execute function app_private.set_updated_at();

create table if not exists public.document_revisions (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  document_id uuid not null,
  revision_no int not null check (revision_no >= 1),
  storage_bucket text not null,
  storage_key text not null,
  original_filename text not null,
  media_type text not null,
  file_bytes bigint not null check (file_bytes > 0),
  content_sha256 text not null,
  page_count int,
  extraction_format text,
  extractor_version text,
  metadata jsonb not null default '{}'::jsonb,
  status text not null default 'queued'
    check (status in (
      'draft', 'uploading', 'queued', 'validating', 'extracting',
      'chunking', 'embedding', 'verifying', 'ready', 'failed', 'deleting', 'deleted'
    )),
  indexed_at timestamptz,
  failed_reason_code text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (workspace_id, id),
  unique (workspace_id, document_id, revision_no),
  unique (storage_bucket, storage_key),
  foreign key (workspace_id, document_id) references public.documents(workspace_id, id) on delete cascade
);

create index if not exists document_revisions_sha_idx
  on public.document_revisions (workspace_id, content_sha256);
create index if not exists document_revisions_status_idx
  on public.document_revisions (workspace_id, status);

-- Deferred FK from documents.active_revision_id -> document_revisions
do $$
begin
  if not exists (
    select 1 from pg_constraint where conname = 'documents_active_revision_fk'
  ) then
    alter table public.documents
      add constraint documents_active_revision_fk
      foreign key (workspace_id, active_revision_id)
      references public.document_revisions(workspace_id, id)
      on delete set null;
  end if;
end $$;

create table if not exists public.document_pages (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  revision_id uuid not null,
  page_no int not null check (page_no >= 1),
  section_path text,
  extracted_text text not null,
  text_sha256 text not null,
  extractor_metadata jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  unique (workspace_id, id),
  unique (workspace_id, revision_id, page_no),
  foreign key (workspace_id, revision_id) references public.document_revisions(workspace_id, id) on delete cascade
);

create table if not exists public.document_chunks (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  revision_id uuid not null,
  chunk_no int not null check (chunk_no >= 0),
  text_content text not null,
  chunk_sha256 text not null,
  token_estimate int not null check (token_estimate >= 0),
  section_path text,
  page_start int,
  page_end int,
  locator jsonb not null default '{}'::jsonb,
  chunker_version text not null,
  search_vector tsvector generated always as (to_tsvector('english', text_content)) stored,
  created_at timestamptz not null default now(),
  unique (workspace_id, id),
  unique (workspace_id, revision_id, chunk_no, chunker_version),
  foreign key (workspace_id, revision_id) references public.document_revisions(workspace_id, id) on delete cascade
);

create index if not exists document_chunks_revision_idx
  on public.document_chunks (workspace_id, revision_id, chunk_no);
create index if not exists document_chunks_lexical_gin_idx
  on public.document_chunks using gin (search_vector);

create table if not exists public.upload_sessions (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  created_by uuid not null references auth.users(id),
  document_id uuid,
  expected_bytes bigint not null check (expected_bytes > 0),
  declared_mime text not null,
  storage_key text not null unique,
  request_key text not null,
  expires_at timestamptz not null,
  status text not null default 'pending'
    check (status in ('pending', 'completed', 'expired', 'canceled')),
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  unique (workspace_id, created_by, request_key)
);

create table if not exists public.ingestion_jobs (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  revision_id uuid not null,
  job_type text not null default 'ingest',
  status text not null default 'queued'
    check (status in ('queued', 'running', 'retry_wait', 'succeeded', 'failed', 'canceled')),
  stage text not null default 'queued',
  progress_percent smallint not null default 0 check (progress_percent between 0 and 100),
  attempt_count int not null default 0 check (attempt_count >= 0),
  max_attempts int not null default 3 check (max_attempts >= 1),
  next_attempt_at timestamptz,
  lease_until timestamptz,
  error_code text,
  error_message_safe text,
  correlation_id text,
  job_key text not null unique,
  started_at timestamptz,
  finished_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  foreign key (workspace_id, revision_id) references public.document_revisions(workspace_id, id) on delete cascade
);

create index if not exists ingestion_jobs_status_next_idx
  on public.ingestion_jobs (status, next_attempt_at);
create index if not exists ingestion_jobs_workspace_revision_idx
  on public.ingestion_jobs (workspace_id, revision_id);

create table if not exists public.job_outbox (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  event_kind text not null,
  aggregate_id uuid not null,
  dedupe_key text not null unique,
  payload jsonb not null default '{}'::jsonb,
  status text not null default 'pending'
    check (status in ('pending', 'dispatched', 'failed')),
  attempt_count int not null default 0,
  next_attempt_at timestamptz not null default now(),
  created_at timestamptz not null default now()
);

-- -----------------------------------------------------------------------------
-- Embedding Profile Registry & Fixed-Dimension pgvector Relation (e001 = 1536)
-- -----------------------------------------------------------------------------
create table if not exists public.embedding_profiles (
  id uuid primary key,
  provider text not null,
  model_identifier text not null,
  model_revision text not null default 'v1',
  dimensions int not null check (dimensions > 0),
  metric text not null default 'cosine' check (metric in ('cosine', 'inner_product', 'l2')),
  normalized boolean not null default true,
  physical_relation_key text not null unique,
  status text not null default 'active' check (status in ('active', 'building', 'retired')),
  created_at timestamptz not null default now(),
  unique (provider, model_identifier, model_revision, dimensions, metric)
);

insert into public.embedding_profiles (
  id, provider, model_identifier, model_revision, dimensions, metric, normalized, physical_relation_key, status
)
values (
  '00000000-0000-0000-0000-000000000001'::uuid,
  'openai',
  'text-embedding-3-small',
  'v1',
  1536,
  'cosine',
  true,
  'chunk_embeddings_e001',
  'active'
)
on conflict (id) do nothing;

create table if not exists public.workspace_embedding_config (
  workspace_id uuid primary key references public.workspaces(id) on delete cascade,
  active_profile_id uuid not null references public.embedding_profiles(id),
  building_profile_id uuid references public.embedding_profiles(id),
  migration_state text not null default 'idle'
    check (migration_state in ('idle', 'backfilling', 'verifying', 'failed')),
  migration_started_at timestamptz,
  updated_at timestamptz not null default now()
);

create table if not exists public.chunk_embeddings_e001 (
  workspace_id uuid not null,
  chunk_id uuid not null,
  profile_id uuid not null references public.embedding_profiles(id),
  embedding extensions.vector(1536) not null,
  input_sha256 text not null,
  embedded_at timestamptz not null default now(),
  primary key (workspace_id, chunk_id),
  foreign key (workspace_id, chunk_id) references public.document_chunks(workspace_id, id) on delete cascade,
  check (profile_id = '00000000-0000-0000-0000-000000000001'::uuid)
);

create index if not exists chunk_e001_hnsw_cosine_idx
  on public.chunk_embeddings_e001 using hnsw (embedding extensions.vector_cosine_ops);

-- -----------------------------------------------------------------------------
-- RLS on all document, job, outbox, and embedding tables
-- -----------------------------------------------------------------------------
alter table public.documents enable row level security;
alter table public.document_revisions enable row level security;
alter table public.document_pages enable row level security;
alter table public.document_chunks enable row level security;
alter table public.upload_sessions enable row level security;
alter table public.ingestion_jobs enable row level security;
alter table public.job_outbox enable row level security;
alter table public.workspace_embedding_config enable row level security;
alter table public.chunk_embeddings_e001 enable row level security;

revoke all on public.documents from anon, authenticated;
grant select on public.documents to authenticated;
drop policy if exists documents_select_member on public.documents;
create policy documents_select_member on public.documents
  for select to authenticated
  using (app_private.is_active_member(workspace_id) and deleted_at is null);

revoke all on public.document_revisions from anon, authenticated;
grant select on public.document_revisions to authenticated;
drop policy if exists document_revisions_select_member on public.document_revisions;
create policy document_revisions_select_member on public.document_revisions
  for select to authenticated
  using (app_private.is_active_member(workspace_id) and status <> 'deleted');

-- Server/worker-only tables (zero direct browser access)
revoke all on public.document_pages from anon, authenticated;
revoke all on public.document_chunks from anon, authenticated;
revoke all on public.upload_sessions from anon, authenticated;
revoke all on public.ingestion_jobs from anon, authenticated;
revoke all on public.job_outbox from anon, authenticated;
revoke all on public.workspace_embedding_config from anon, authenticated;
revoke all on public.chunk_embeddings_e001 from anon, authenticated;
