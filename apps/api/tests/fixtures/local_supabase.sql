-- Disposable CI database only. This simulates Supabase's schema, not the Auth or Storage services.
do $$ begin
  if current_database() <> 'studynest_ci' then
    raise exception 'Fixture requires an isolated studynest_ci database';
  end if;
end $$;
create role authenticated;
create role anon;
create role service_role;
create schema auth;
create table auth.users(id uuid primary key);
create function auth.uid() returns uuid language sql stable as $$
  select nullif(current_setting('request.jwt.claim.sub',true),'')::uuid
$$;
create schema storage;
create table storage.buckets(id text primary key,name text,public boolean,file_size_limit bigint,allowed_mime_types text[]);
create table storage.objects(id uuid default gen_random_uuid(),name text,bucket_id text);
alter table storage.objects enable row level security;
create function storage.foldername(text) returns text[] language sql as $$
  select string_to_array($1,'/')
$$;
grant usage on schema storage,auth to authenticated;
grant select,insert,delete on storage.objects to authenticated;
