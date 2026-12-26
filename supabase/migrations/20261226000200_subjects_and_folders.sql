-- =============================================================================
-- Migration: 20261226000200_subjects_and_folders.sql
-- Purpose:   Tenant-scoped subjects and folders with composite tenant foreign
--            keys, normalized unique active names, indexes, and RLS policies.
-- Rollback:  Additive migration. Forward-fix preferred; on empty dev DB drop
--            folders then subjects.
-- =============================================================================

create table if not exists public.subjects (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  created_by uuid not null references auth.users(id),
  name text not null check (char_length(trim(name)) between 1 and 120),
  description text check (description is null or char_length(description) <= 500),
  color_key text not null default 'indigo',
  icon_key text not null default 'book',
  archived_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (workspace_id, id)
);

create unique index if not exists subjects_workspace_active_name_uidx
  on public.subjects (workspace_id, lower(trim(name)))
  where archived_at is null;

create index if not exists subjects_workspace_archived_idx
  on public.subjects (workspace_id, archived_at, updated_at desc);

drop trigger if exists trg_subjects_updated_at on public.subjects;
create trigger trg_subjects_updated_at
  before update on public.subjects
  for each row execute function app_private.set_updated_at();

create table if not exists public.folders (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  subject_id uuid,
  parent_folder_id uuid,
  name text not null check (char_length(trim(name)) between 1 and 120),
  created_by uuid not null references auth.users(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, subject_id) references public.subjects(workspace_id, id) on delete set null,
  foreign key (workspace_id, parent_folder_id) references public.folders(workspace_id, id) on delete cascade,
  check (parent_folder_id is null or parent_folder_id <> id)
);

create index if not exists folders_workspace_subject_parent_idx
  on public.folders (workspace_id, subject_id, parent_folder_id);

drop trigger if exists trg_folders_updated_at on public.folders;
create trigger trg_folders_updated_at
  before update on public.folders
  for each row execute function app_private.set_updated_at();

-- Row-Level Security & least-privilege column grants
alter table public.subjects enable row level security;
alter table public.folders enable row level security;

revoke all on public.subjects from anon, authenticated;
grant select, insert, delete on public.subjects to authenticated;
grant update (name, description, color_key, icon_key, archived_at) on public.subjects to authenticated;

drop policy if exists subjects_select_member on public.subjects;
create policy subjects_select_member on public.subjects
  for select to authenticated
  using (app_private.is_active_member(workspace_id));

drop policy if exists subjects_insert_member on public.subjects;
create policy subjects_insert_member on public.subjects
  for insert to authenticated
  with check (app_private.is_active_member(workspace_id) and created_by = auth.uid());

drop policy if exists subjects_update_member on public.subjects;
create policy subjects_update_member on public.subjects
  for update to authenticated
  using (app_private.is_active_member(workspace_id) and created_by = auth.uid())
  with check (app_private.is_active_member(workspace_id) and created_by = auth.uid());

drop policy if exists subjects_delete_member on public.subjects;
create policy subjects_delete_member on public.subjects
  for delete to authenticated
  using (app_private.is_active_member(workspace_id) and created_by = auth.uid());

revoke all on public.folders from anon, authenticated;
grant select, insert, delete on public.folders to authenticated;
grant update (name, subject_id, parent_folder_id) on public.folders to authenticated;

drop policy if exists folders_select_member on public.folders;
create policy folders_select_member on public.folders
  for select to authenticated
  using (app_private.is_active_member(workspace_id));

drop policy if exists folders_insert_member on public.folders;
create policy folders_insert_member on public.folders
  for insert to authenticated
  with check (app_private.is_active_member(workspace_id) and created_by = auth.uid());

drop policy if exists folders_update_member on public.folders;
create policy folders_update_member on public.folders
  for update to authenticated
  using (app_private.is_active_member(workspace_id) and created_by = auth.uid())
  with check (app_private.is_active_member(workspace_id) and created_by = auth.uid());

drop policy if exists folders_delete_member on public.folders;
create policy folders_delete_member on public.folders
  for delete to authenticated
  using (app_private.is_active_member(workspace_id) and created_by = auth.uid());
