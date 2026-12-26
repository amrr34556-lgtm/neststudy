-- =============================================================================
-- Migration: 20261226000500_study_tools.sql
-- Purpose:   Study artifacts, notes/summaries, flashcard decks/cards/reviews,
--            quizzes/questions/options/attempts/answers, and RLS policies.
-- Rollback:  Additive migration. Forward-fix preferred.
-- =============================================================================

create table if not exists public.study_artifacts (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  created_by uuid not null references auth.users(id),
  kind text not null check (kind in ('personal_note', 'summary', 'flashcard_deck', 'quiz')),
  title text not null check (char_length(trim(title)) between 1 and 200),
  subject_id uuid,
  status text not null default 'ready' check (status in ('queued', 'generating', 'ready', 'failed')),
  model_run_id uuid,
  generation_config jsonb not null default '{}'::jsonb,
  deleted_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, subject_id) references public.subjects(workspace_id, id) on delete set null,
  foreign key (workspace_id, model_run_id) references public.model_runs(workspace_id, id) on delete set null
);

create index if not exists study_artifacts_workspace_kind_idx
  on public.study_artifacts (workspace_id, kind, status, updated_at desc);

create table if not exists public.artifact_sources (
  workspace_id uuid not null,
  artifact_id uuid not null,
  revision_id uuid not null,
  primary key (workspace_id, artifact_id, revision_id),
  foreign key (workspace_id, artifact_id) references public.study_artifacts(workspace_id, id) on delete cascade,
  foreign key (workspace_id, revision_id) references public.document_revisions(workspace_id, id) on delete cascade
);

create table if not exists public.notes (
  workspace_id uuid not null,
  artifact_id uuid not null,
  content_markdown text not null default '',
  version_no int not null default 1 check (version_no >= 1),
  last_edited_by uuid not null references auth.users(id),
  updated_at timestamptz not null default now(),
  primary key (workspace_id, artifact_id),
  foreign key (workspace_id, artifact_id) references public.study_artifacts(workspace_id, id) on delete cascade
);

create table if not exists public.flashcard_decks (
  workspace_id uuid not null,
  artifact_id uuid not null,
  description text,
  algorithm_version text not null default 'sm2-v1',
  primary key (workspace_id, artifact_id),
  foreign key (workspace_id, artifact_id) references public.study_artifacts(workspace_id, id) on delete cascade
);

create table if not exists public.flashcards (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  deck_id uuid not null,
  front_text text not null check (char_length(trim(front_text)) >= 1),
  back_text text not null check (char_length(trim(back_text)) >= 1),
  position int not null default 0,
  deleted_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, deck_id) references public.flashcard_decks(workspace_id, artifact_id) on delete cascade
);

create table if not exists public.flashcard_review_state (
  workspace_id uuid not null,
  user_id uuid not null references auth.users(id),
  card_id uuid not null,
  due_at timestamptz not null default now(),
  last_reviewed_at timestamptz,
  interval_days real not null default 0,
  ease_factor real not null default 2.5,
  review_count int not null default 0,
  lapse_count int not null default 0,
  primary key (workspace_id, user_id, card_id),
  foreign key (workspace_id, card_id) references public.flashcards(workspace_id, id) on delete cascade
);

create table if not exists public.flashcard_review_events (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  user_id uuid not null references auth.users(id),
  card_id uuid not null,
  rating text not null check (rating in ('again', 'hard', 'good', 'easy')),
  elapsed_ms int,
  due_at_after timestamptz not null,
  idempotency_key text not null,
  created_at timestamptz not null default now(),
  unique (workspace_id, user_id, idempotency_key),
  foreign key (workspace_id, card_id) references public.flashcards(workspace_id, id) on delete cascade
);

create table if not exists public.quizzes (
  workspace_id uuid not null,
  artifact_id uuid not null,
  difficulty text not null default 'medium' check (difficulty in ('easy', 'medium', 'hard')),
  time_limit_seconds int,
  published_version int not null default 1,
  question_count int not null default 0,
  primary key (workspace_id, artifact_id),
  foreign key (workspace_id, artifact_id) references public.study_artifacts(workspace_id, id) on delete cascade
);

create table if not exists public.quiz_questions (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  quiz_id uuid not null,
  quiz_version int not null default 1,
  question_type text not null default 'mcq',
  stem text not null,
  position int not null,
  explanation text not null,
  points int not null default 1,
  citation_id uuid,
  unique (workspace_id, id),
  unique (workspace_id, quiz_id, quiz_version, position),
  foreign key (workspace_id, quiz_id) references public.quizzes(workspace_id, artifact_id) on delete cascade
);

create table if not exists public.quiz_options (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  question_id uuid not null,
  option_text text not null,
  position int not null,
  is_correct boolean not null default false,
  unique (workspace_id, id),
  unique (workspace_id, question_id, position),
  foreign key (workspace_id, question_id) references public.quiz_questions(workspace_id, id) on delete cascade
);

create table if not exists public.quiz_attempts (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null,
  quiz_id uuid not null,
  quiz_version int not null,
  user_id uuid not null references auth.users(id),
  status text not null default 'in_progress' check (status in ('in_progress', 'submitted', 'expired')),
  started_at timestamptz not null default now(),
  deadline_at timestamptz,
  submitted_at timestamptz,
  score_points int,
  max_points int not null default 0,
  duration_seconds int,
  submit_key text,
  unique (workspace_id, id),
  foreign key (workspace_id, quiz_id) references public.quizzes(workspace_id, artifact_id) on delete cascade
);

create table if not exists public.quiz_answers (
  workspace_id uuid not null,
  attempt_id uuid not null,
  question_id uuid not null,
  selected_option_ids uuid[] not null default '{}',
  is_flagged boolean not null default false,
  is_correct boolean,
  awarded_points int,
  answered_at timestamptz not null default now(),
  primary key (workspace_id, attempt_id, question_id),
  foreign key (workspace_id, attempt_id) references public.quiz_attempts(workspace_id, id) on delete cascade,
  foreign key (workspace_id, question_id) references public.quiz_questions(workspace_id, id) on delete cascade
);

-- RLS Policies
alter table public.study_artifacts enable row level security;
alter table public.artifact_sources enable row level security;
alter table public.notes enable row level security;
alter table public.flashcard_decks enable row level security;
alter table public.flashcards enable row level security;
alter table public.flashcard_review_state enable row level security;
alter table public.flashcard_review_events enable row level security;
alter table public.quizzes enable row level security;
alter table public.quiz_questions enable row level security;
alter table public.quiz_options enable row level security;
alter table public.quiz_attempts enable row level security;
alter table public.quiz_answers enable row level security;

revoke all on public.study_artifacts, public.artifact_sources, public.notes,
  public.flashcard_decks, public.flashcards, public.flashcard_review_state,
  public.flashcard_review_events, public.quizzes, public.quiz_questions,
  public.quiz_options, public.quiz_attempts, public.quiz_answers
  from anon, authenticated;

grant select on public.study_artifacts, public.notes, public.flashcard_decks,
  public.flashcards, public.flashcard_review_state, public.quizzes, public.quiz_attempts
  to authenticated;

drop policy if exists study_artifacts_select on public.study_artifacts;
create policy study_artifacts_select on public.study_artifacts
  for select to authenticated using (app_private.is_active_member(workspace_id) and deleted_at is null);

drop policy if exists notes_select on public.notes;
create policy notes_select on public.notes
  for select to authenticated using (app_private.is_active_member(workspace_id));

drop policy if exists flashcard_decks_select on public.flashcard_decks;
create policy flashcard_decks_select on public.flashcard_decks
  for select to authenticated using (app_private.is_active_member(workspace_id));

drop policy if exists flashcards_select on public.flashcards;
create policy flashcards_select on public.flashcards
  for select to authenticated using (app_private.is_active_member(workspace_id) and deleted_at is null);

drop policy if exists flashcard_review_state_select on public.flashcard_review_state;
create policy flashcard_review_state_select on public.flashcard_review_state
  for select to authenticated using (app_private.is_active_member(workspace_id) and user_id = auth.uid());

drop policy if exists quizzes_select on public.quizzes;
create policy quizzes_select on public.quizzes
  for select to authenticated using (app_private.is_active_member(workspace_id));

drop policy if exists quiz_attempts_select on public.quiz_attempts;
create policy quiz_attempts_select on public.quiz_attempts
  for select to authenticated using (app_private.is_active_member(workspace_id) and user_id = auth.uid());
-- Note: quiz_options (is_correct) and quiz_questions (explanation) have zero direct client SELECT;
-- served exclusively through FastAPI which strips answer keys during active attempts.
