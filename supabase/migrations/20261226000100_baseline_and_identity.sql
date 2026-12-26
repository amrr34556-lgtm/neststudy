-- =============================================================================
-- Migration: 20261226000100_baseline_and_identity.sql
-- Purpose:   Baseline extensions, private security helpers, identity/profile,
--            personal workspaces (1 per user in v1), memberships, preferences,
--            platform_admins, and default-deny RLS policies.
-- Rollback:  Additive migration. Forward-fix preferred; to revert on an empty
--            dev DB only, drop tables in reverse dependency order and drop
--            schema app_private.
-- =============================================================================

create extension if not exists pgcrypto;
create schema if not exists extensions;
create extension if not exists vector with schema extensions;

create schema if not exists app_private;
revoke all on schema app_private from public;
grant usage on schema app_private to authenticated;

-- Generic updated_at trigger helper
create or replace function app_private.set_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

-- -----------------------------------------------------------------------------
-- 1. Profiles (1:1 with auth.users)
-- -----------------------------------------------------------------------------
create table if not exists public.profiles (
  user_id uuid primary key references auth.users(id) on delete cascade,
  display_name text not null default '',
  avatar_path text,
  locale text not null default 'en',
  timezone text not null default 'UTC',
  account_status text not null default 'active'
    check (account_status in ('active', 'suspended', 'deleting', 'deleted')),
  onboarded_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists profiles_account_status_idx
  on public.profiles(account_status);

drop trigger if exists trg_profiles_updated_at on public.profiles;
create trigger trg_profiles_updated_at
  before update on public.profiles
  for each row execute function app_private.set_updated_at();

-- -----------------------------------------------------------------------------
-- 2. Workspaces (v1: exactly one personal workspace per user)
-- -----------------------------------------------------------------------------
create table if not exists public.workspaces (
  id uuid primary key default gen_random_uuid(),
  owner_user_id uuid not null references auth.users(id) on delete cascade,
  name text not null default 'Personal Study Workspace',
  slug text,
  status text not null default 'active'
    check (status in ('active', 'suspended', 'deleting', 'deleted')),
  deleted_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (owner_user_id)
);

create index if not exists workspaces_status_idx
  on public.workspaces(status);

drop trigger if exists trg_workspaces_updated_at on public.workspaces;
create trigger trg_workspaces_updated_at
  before update on public.workspaces
  for each row execute function app_private.set_updated_at();

-- -----------------------------------------------------------------------------
-- 3. Workspace Members
-- -----------------------------------------------------------------------------
create table if not exists public.workspace_members (
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  role text not null check (role in ('owner', 'member')),
  status text not null default 'active'
    check (status in ('active', 'invited', 'revoked')),
  joined_at timestamptz default now(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  primary key (workspace_id, user_id)
);

create index if not exists workspace_members_user_idx
  on public.workspace_members(user_id, status, workspace_id);

drop trigger if exists trg_workspace_members_updated_at on public.workspace_members;
create trigger trg_workspace_members_updated_at
  before update on public.workspace_members
  for each row execute function app_private.set_updated_at();

-- -----------------------------------------------------------------------------
-- 4. User Preferences (self-only)
-- -----------------------------------------------------------------------------
create table if not exists public.user_preferences (
  user_id uuid primary key references auth.users(id) on delete cascade,
  preferred_language text not null default 'en',
  theme text not null default 'system'
    check (theme in ('light', 'dark', 'system')),
  learning_level text not null default 'university'
    check (learning_level in ('high_school', 'university', 'graduate', 'self_paced')),
  response_style text not null default 'balanced'
    check (response_style in ('concise', 'balanced', 'detailed', 'socratic')),
  daily_goal_minutes int not null default 30
    check (daily_goal_minutes between 5 and 720),
  notifications jsonb not null default '{}'::jsonb,
  accessibility jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

drop trigger if exists trg_user_preferences_updated_at on public.user_preferences;
create trigger trg_user_preferences_updated_at
  before update on public.user_preferences
  for each row execute function app_private.set_updated_at();

-- -----------------------------------------------------------------------------
-- 5. Platform Admins (server/service-managed only; never client-writable)
-- -----------------------------------------------------------------------------
create table if not exists public.platform_admins (
  user_id uuid primary key references auth.users(id) on delete cascade,
  role text not null check (role in ('support', 'admin', 'super_admin')),
  active boolean not null default true,
  granted_by uuid references auth.users(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

drop trigger if exists trg_platform_admins_updated_at on public.platform_admins;
create trigger trg_platform_admins_updated_at
  before update on public.platform_admins
  for each row execute function app_private.set_updated_at();

-- -----------------------------------------------------------------------------
-- 6. Non-recursive SECURITY DEFINER Membership & Admin Helpers
-- -----------------------------------------------------------------------------
create or replace function app_private.is_active_member(target_workspace uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.workspace_members m
    join public.workspaces ws on ws.id = m.workspace_id
    where m.workspace_id = target_workspace
      and m.user_id = auth.uid()
      and m.status = 'active'
      and ws.status = 'active'
  );
$$;

revoke all on function app_private.is_active_member(uuid) from public;
grant execute on function app_private.is_active_member(uuid) to authenticated;

create or replace function app_private.is_platform_admin()
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (
    select 1
    from public.platform_admins pa
    where pa.user_id = auth.uid()
      and pa.active = true
  );
$$;

revoke all on function app_private.is_platform_admin() from public;
grant execute on function app_private.is_platform_admin() to authenticated;

-- -----------------------------------------------------------------------------
-- 7. Row-Level Security & Least-Privilege Grants
-- -----------------------------------------------------------------------------
alter table public.profiles enable row level security;
alter table public.workspaces enable row level security;
alter table public.workspace_members enable row level security;
alter table public.user_preferences enable row level security;
alter table public.platform_admins enable row level security;

-- Profiles: self-only read/update on safe columns; account_status is server-only
revoke all on public.profiles from anon, authenticated;
grant select on public.profiles to authenticated;
grant update (display_name, avatar_path, locale, timezone, onboarded_at) on public.profiles to authenticated;

drop policy if exists profiles_select_self on public.profiles;
create policy profiles_select_self on public.profiles
  for select to authenticated
  using (user_id = auth.uid());

drop policy if exists profiles_update_self on public.profiles;
create policy profiles_update_self on public.profiles
  for update to authenticated
  using (user_id = auth.uid() and account_status = 'active')
  with check (user_id = auth.uid() and account_status = 'active');

-- Workspaces: read active membership; update name only for owner
revoke all on public.workspaces from anon, authenticated;
grant select on public.workspaces to authenticated;
grant update (name) on public.workspaces to authenticated;

drop policy if exists workspaces_select_member on public.workspaces;
create policy workspaces_select_member on public.workspaces
  for select to authenticated
  using (app_private.is_active_member(id));

drop policy if exists workspaces_update_owner on public.workspaces;
create policy workspaces_update_owner on public.workspaces
  for update to authenticated
  using (owner_user_id = auth.uid() and status = 'active')
  with check (owner_user_id = auth.uid() and status = 'active');

-- Workspace members: read own active membership only; no client mutation
revoke all on public.workspace_members from anon, authenticated;
grant select on public.workspace_members to authenticated;

drop policy if exists workspace_members_select_self on public.workspace_members;
create policy workspace_members_select_self on public.workspace_members
  for select to authenticated
  using (user_id = auth.uid() and app_private.is_active_member(workspace_id));

-- User preferences: self-only read/insert/update
revoke all on public.user_preferences from anon, authenticated;
grant select, insert, update on public.user_preferences to authenticated;

drop policy if exists user_preferences_select_self on public.user_preferences;
create policy user_preferences_select_self on public.user_preferences
  for select to authenticated
  using (user_id = auth.uid());

drop policy if exists user_preferences_insert_self on public.user_preferences;
create policy user_preferences_insert_self on public.user_preferences
  for insert to authenticated
  with check (user_id = auth.uid());

drop policy if exists user_preferences_update_self on public.user_preferences;
create policy user_preferences_update_self on public.user_preferences
  for update to authenticated
  using (user_id = auth.uid())
  with check (user_id = auth.uid());

-- Platform admins: zero direct client access
revoke all on public.platform_admins from anon, authenticated;
