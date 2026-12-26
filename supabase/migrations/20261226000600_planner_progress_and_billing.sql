-- =============================================================================
-- Migration: 20261226000600_planner_progress_and_billing.sql
-- Purpose:   Phase 7 planner tasks, study sessions, daily metrics, deletion
--            requests; Phase 8 plans, prices, subscriptions, entitlements,
--            webhook events, invoices, quota buckets, usage events, audit logs.
-- Rollback:  Additive migration. Forward-fix preferred.
-- =============================================================================

-- Phase 7: Planner, Progress, Privacy Lifecycle
create table if not exists public.study_tasks (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  user_id uuid not null references auth.users(id),
  subject_id uuid,
  artifact_id uuid,
  title text not null check (char_length(trim(title)) between 1 and 200),
  due_at timestamptz,
  start_at timestamptz,
  estimated_minutes int check (estimated_minutes is null or estimated_minutes between 5 and 600),
  priority text not null default 'medium' check (priority in ('low', 'medium', 'high')),
  status text not null default 'todo' check (status in ('todo', 'in_progress', 'completed')),
  completed_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (workspace_id, id),
  foreign key (workspace_id, subject_id) references public.subjects(workspace_id, id) on delete set null
);

create index if not exists study_tasks_workspace_due_idx
  on public.study_tasks (workspace_id, user_id, due_at);

create table if not exists public.study_sessions (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  user_id uuid not null references auth.users(id),
  subject_id uuid,
  activity_kind text not null check (activity_kind in ('chat', 'notes', 'flashcards', 'quiz', 'reading')),
  artifact_id uuid,
  started_at timestamptz not null default now(),
  ended_at timestamptz,
  active_seconds int not null default 0 check (active_seconds between 0 and 43200),
  idempotency_key text not null,
  unique (workspace_id, user_id, idempotency_key),
  foreign key (workspace_id, subject_id) references public.subjects(workspace_id, id) on delete set null
);

create table if not exists public.study_daily_metrics (
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  user_id uuid not null references auth.users(id),
  local_day date not null,
  timezone text not null default 'UTC',
  active_minutes int not null default 0,
  cards_reviewed int not null default 0,
  cards_mastered int not null default 0,
  quiz_attempts int not null default 0,
  quiz_points_earned int not null default 0,
  quiz_points_possible int not null default 0,
  primary key (workspace_id, user_id, local_day)
);

create table if not exists public.data_deletion_requests (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid references public.workspaces(id) on delete set null,
  user_id uuid not null references auth.users(id),
  scope text not null check (scope in ('export', 'account_deletion')),
  status text not null default 'requested' check (status in ('requested', 'processing', 'completed', 'failed')),
  requested_at timestamptz not null default now(),
  completed_at timestamptz,
  error_code text
);

-- Phase 8: Billing, Subscriptions, Entitlements, Quotas, Audit
create table if not exists public.plans (
  id uuid primary key default gen_random_uuid(),
  code text not null unique,
  name text not null,
  active boolean not null default true,
  feature_flags jsonb not null default '{}'::jsonb,
  limits jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create table if not exists public.plan_prices (
  id uuid primary key default gen_random_uuid(),
  plan_id uuid not null references public.plans(id) on delete cascade,
  currency char(3) not null default 'USD',
  amount_minor bigint not null check (amount_minor >= 0),
  interval text not null check (interval in ('month', 'year')),
  provider_price_id text not null unique,
  active boolean not null default true,
  created_at timestamptz not null default now()
);

create table if not exists public.billing_customers (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  provider text not null,
  provider_customer_id text not null,
  billing_email text,
  created_at timestamptz not null default now(),
  unique (workspace_id, provider),
  unique (provider, provider_customer_id)
);

create table if not exists public.subscriptions (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  plan_id uuid not null references public.plans(id),
  price_id uuid references public.plan_prices(id),
  provider text,
  provider_subscription_id text,
  status text not null check (status in ('free', 'trialing', 'active', 'past_due', 'canceled', 'expired', 'unpaid', 'pending')),
  current_period_start timestamptz not null default now(),
  current_period_end timestamptz not null default (now() + interval '30 days'),
  cancel_at_period_end boolean not null default false,
  effective_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (provider, provider_subscription_id)
);

create table if not exists public.workspace_entitlements (
  workspace_id uuid primary key references public.workspaces(id) on delete cascade,
  effective_plan_id uuid not null references public.plans(id),
  subscription_id uuid references public.subscriptions(id),
  effective_features jsonb not null default '{}'::jsonb,
  effective_limits jsonb not null default '{}'::jsonb,
  version bigint not null default 1,
  effective_until timestamptz,
  updated_at timestamptz not null default now()
);

create table if not exists public.billing_webhook_events (
  id uuid primary key default gen_random_uuid(),
  provider text not null,
  event_id text not null,
  event_type text not null,
  workspace_id uuid,
  status text not null default 'received' check (status in ('received', 'processed', 'ignored', 'failed')),
  payload_minimized jsonb not null default '{}'::jsonb,
  received_at timestamptz not null default now(),
  processed_at timestamptz,
  error_code text,
  unique (provider, event_id)
);

create table if not exists public.invoices (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  provider_invoice_id text not null,
  provider text not null,
  currency char(3) not null default 'USD',
  amount_minor bigint not null check (amount_minor >= 0),
  status text not null,
  issued_at timestamptz not null default now(),
  hosted_receipt_ref text,
  unique (provider, provider_invoice_id)
);

create table if not exists public.quota_buckets (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  metric text not null,
  period_start timestamptz not null,
  period_end timestamptz not null,
  limit_value bigint not null check (limit_value >= 0),
  consumed bigint not null default 0 check (consumed >= 0),
  reserved bigint not null default 0 check (reserved >= 0),
  version bigint not null default 1,
  unique (workspace_id, metric, period_start)
);

create table if not exists public.usage_events (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  user_id uuid references auth.users(id),
  metric text not null,
  quantity bigint not null,
  operation_id uuid not null,
  operation_kind text not null,
  event_phase text not null check (event_phase in ('reserve', 'commit', 'release', 'adjust')),
  bucket_id uuid references public.quota_buckets(id),
  metadata jsonb not null default '{}'::jsonb,
  idempotency_key text not null,
  created_at timestamptz not null default now(),
  unique (workspace_id, idempotency_key)
);

create table if not exists public.idempotency_records (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  user_id uuid not null references auth.users(id),
  operation text not null,
  key text not null,
  request_sha256 text not null,
  status text not null,
  resource_id uuid,
  response_json jsonb,
  expires_at timestamptz not null,
  created_at timestamptz not null default now(),
  unique (workspace_id, user_id, operation, key)
);

create table if not exists public.audit_logs (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid,
  actor_user_id uuid,
  actor_kind text not null,
  action text not null,
  resource_type text not null,
  resource_id uuid,
  result text not null,
  correlation_id text,
  metadata_safe jsonb not null default '{}'::jsonb,
  created_at timestamptz not null default now()
);

create index if not exists audit_logs_created_idx on public.audit_logs (created_at desc);

create table if not exists public.support_tickets (
  id uuid primary key default gen_random_uuid(),
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  created_by uuid not null references auth.users(id),
  category text not null,
  subject text not null,
  body text not null,
  status text not null default 'open' check (status in ('open', 'in_progress', 'resolved', 'closed')),
  assigned_admin_id uuid references auth.users(id),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

-- Seed configurable test-only plans (Free / Student Plus / Study Pro)
insert into public.plans (code, name, active, feature_flags, limits)
values
  (
    'free',
    'Free',
    true,
    '{"grounded_chat": true, "study_tools": true, "priority_ingestion": false}'::jsonb,
    '{"subjects": 2, "documents": 5, "ai_questions_monthly": 25, "storage_bytes": 52428800}'::jsonb
  ),
  (
    'plus',
    'Student Plus',
    true,
    '{"grounded_chat": true, "study_tools": true, "priority_ingestion": true}'::jsonb,
    '{"subjects": 15, "documents": 100, "ai_questions_monthly": 500, "storage_bytes": 1073741824}'::jsonb
  ),
  (
    'pro',
    'Study Pro',
    true,
    '{"grounded_chat": true, "study_tools": true, "priority_ingestion": true, "export": true}'::jsonb,
    '{"subjects": 50, "documents": 500, "ai_questions_monthly": 2000, "storage_bytes": 5368709120}'::jsonb
  )
on conflict (code) do nothing;

-- RLS on all Phase 7 & 8 tables
alter table public.study_tasks enable row level security;
alter table public.study_sessions enable row level security;
alter table public.study_daily_metrics enable row level security;
alter table public.data_deletion_requests enable row level security;
alter table public.plans enable row level security;
alter table public.plan_prices enable row level security;
alter table public.billing_customers enable row level security;
alter table public.subscriptions enable row level security;
alter table public.workspace_entitlements enable row level security;
alter table public.billing_webhook_events enable row level security;
alter table public.invoices enable row level security;
alter table public.quota_buckets enable row level security;
alter table public.usage_events enable row level security;
alter table public.idempotency_records enable row level security;
alter table public.audit_logs enable row level security;
alter table public.support_tickets enable row level security;

revoke all on public.study_tasks, public.study_sessions, public.study_daily_metrics,
  public.data_deletion_requests, public.plans, public.plan_prices,
  public.billing_customers, public.subscriptions, public.workspace_entitlements,
  public.billing_webhook_events, public.invoices, public.quota_buckets,
  public.usage_events, public.idempotency_records, public.audit_logs,
  public.support_tickets from anon, authenticated;

grant select on public.plans, public.plan_prices to anon, authenticated;
drop policy if exists plans_public_read on public.plans;
create policy plans_public_read on public.plans for select to anon, authenticated using (active = true);
drop policy if exists plan_prices_public_read on public.plan_prices;
create policy plan_prices_public_read on public.plan_prices for select to anon, authenticated using (active = true);

grant select on public.study_tasks, public.study_daily_metrics, public.subscriptions,
  public.workspace_entitlements, public.invoices, public.quota_buckets
  to authenticated;

drop policy if exists study_tasks_member on public.study_tasks;
create policy study_tasks_member on public.study_tasks
  for select to authenticated using (app_private.is_active_member(workspace_id));

drop policy if exists study_daily_metrics_member on public.study_daily_metrics;
create policy study_daily_metrics_member on public.study_daily_metrics
  for select to authenticated using (app_private.is_active_member(workspace_id) and user_id = auth.uid());

drop policy if exists subscriptions_member on public.subscriptions;
create policy subscriptions_member on public.subscriptions
  for select to authenticated using (app_private.is_active_member(workspace_id));

drop policy if exists workspace_entitlements_member on public.workspace_entitlements;
create policy workspace_entitlements_member on public.workspace_entitlements
  for select to authenticated using (app_private.is_active_member(workspace_id));

drop policy if exists invoices_member on public.invoices;
create policy invoices_member on public.invoices
  for select to authenticated using (app_private.is_active_member(workspace_id));

drop policy if exists quota_buckets_member on public.quota_buckets;
create policy quota_buckets_member on public.quota_buckets
  for select to authenticated using (app_private.is_active_member(workspace_id));
