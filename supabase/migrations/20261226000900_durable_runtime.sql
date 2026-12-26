-- PostgreSQL 15+. Keep the tenant key intact when detaching a nullable parent.
do $$
declare fk record;
begin
  for fk in
    select c.conrelid::regclass as rel, c.conname, a.attname,
           pg_get_constraintdef(c.oid) as definition
      from pg_constraint c
      join pg_attribute a on a.attrelid=c.conrelid and a.attnum=c.conkey[2]
      join pg_attribute w on w.attrelid=c.conrelid and w.attnum=c.conkey[1]
     where c.contype='f' and c.confdeltype='n' and c.confdelsetcols is null
       and cardinality(c.conkey)=2 and w.attname='workspace_id'
       and c.conrelid in ('public.folders'::regclass, 'public.documents'::regclass,
         'public.conversations'::regclass, 'public.messages'::regclass,
         'public.citations'::regclass, 'public.study_artifacts'::regclass,
         'public.study_tasks'::regclass, 'public.study_sessions'::regclass)
  loop
    execute format('alter table %s drop constraint %I, add constraint %I %s',
       fk.rel, fk.conname, fk.conname,
       replace(fk.definition, 'ON DELETE SET NULL', format('ON DELETE SET NULL (%I)',fk.attname)));
  end loop;
end $$;

alter table public.upload_sessions
  add column if not exists original_filename text,
  add column if not exists storage_bucket text not null default 'studynest-private',
  add column if not exists subject_id uuid;
alter table public.upload_sessions add constraint upload_subject_fk
  foreign key(workspace_id,subject_id) references public.subjects(workspace_id,id)
  on delete set null (subject_id);

-- Versioned domain aggregates for the existing Python stores. No browser grants.
create table app_private.workspace_state (
  workspace_id uuid not null references public.workspaces(id) on delete cascade,
  domain text not null check (domain in ('chat','study','planner','billing')),
  payload jsonb not null check (jsonb_typeof(payload)='object'),
  version integer not null default 1 check(version=1),
  updated_at timestamptz not null default now(),
  primary key (workspace_id,domain)
);
create table app_private.platform_settings (
  singleton boolean primary key default true check(singleton),
  payload jsonb not null
);
create table app_private.request_limits (
  fingerprint text primary key,
  expires_at timestamptz not null,
  hits integer not null
);
create index request_limits_expiry on app_private.request_limits(expires_at);
create table app_private.object_removals (
  bucket text not null, object_key text not null,
  created_at timestamptz not null default now(),
  primary key(bucket,object_key)
);
revoke all on app_private.workspace_state, app_private.platform_settings,
  app_private.request_limits, app_private.object_removals from public,anon,authenticated;
alter table app_private.workspace_state enable row level security;
alter table app_private.platform_settings enable row level security;
alter table app_private.request_limits enable row level security;
alter table app_private.object_removals enable row level security;

update storage.buckets set public=false,
  allowed_mime_types=array_append(allowed_mime_types,
  'application/vnd.openxmlformats-officedocument.presentationml.presentation')
where id='studynest-private' and not ('application/vnd.openxmlformats-officedocument.presentationml.presentation'
  =any(allowed_mime_types));

-- Browser-scoped development access must match an actual upload grant.
create or replace function app_private.permitted_object(object_path text, writing boolean)
returns boolean language sql stable security definer set search_path='' as $$
  select exists (
    select 1 from public.upload_sessions u
    join public.profiles p on p.user_id=u.created_by
    where u.created_by=auth.uid() and u.storage_key=object_path and p.account_status='active'
      and u.storage_bucket='studynest-private' and app_private.is_active_member(u.workspace_id)
      and ((u.status='pending' and u.expires_at>now()) or
        (not writing and u.status='completed' and exists (
          select 1 from public.documents d where d.id=u.document_id
          and d.workspace_id=u.workspace_id and d.deleted_at is null)))
  )
$$;
revoke all on function app_private.permitted_object(text,boolean) from public;
grant execute on function app_private.permitted_object(text,boolean) to authenticated;
alter policy studynest_storage_select_member on storage.objects
  using (bucket_id='studynest-private' and app_private.permitted_object(name,false));
alter policy studynest_storage_insert_member on storage.objects
  with check (bucket_id='studynest-private' and app_private.permitted_object(name,true));
alter policy studynest_storage_delete_member on storage.objects
  using (bucket_id='studynest-private' and app_private.permitted_object(name,false));
