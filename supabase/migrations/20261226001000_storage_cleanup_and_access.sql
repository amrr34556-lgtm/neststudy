-- The API owns mutations. A suspended member must lose database and storage access.
create or replace function app_private.is_active_member(target_workspace uuid)
returns boolean language sql stable security definer set search_path='' as $$
  select exists (
    select 1 from public.workspace_members m
    join public.workspaces w on w.id=m.workspace_id
    join public.profiles p on p.user_id=m.user_id
    where m.workspace_id=target_workspace and m.user_id=auth.uid()
      and m.status='active' and w.status='active' and w.deleted_at is null
      and p.account_status='active'
  )
$$;

-- No direct browser writes can race the API unit of work.
revoke insert, update, delete on public.subjects,public.folders,public.user_preferences from authenticated;
revoke update(name,description,color_key,icon_key,archived_at) on public.subjects from authenticated;
revoke update(name,subject_id,parent_folder_id) on public.folders from authenticated;
revoke update(name) on public.workspaces from authenticated;
revoke update(display_name,avatar_path,locale,timezone,onboarded_at) on public.profiles from authenticated;

-- An owner-scoped development client may clean up only after deletion commits.
create or replace function app_private.removal_pending(object_path text)
returns boolean language sql stable security definer set search_path='' as $$
  select exists (
    select 1 from app_private.object_removals r
    join public.upload_sessions u on u.storage_bucket=r.bucket and u.storage_key=r.object_key
    where u.created_by=auth.uid() and r.bucket='studynest-private' and r.object_key=object_path
      and app_private.is_active_member(u.workspace_id)
  )
$$;
revoke all on function app_private.removal_pending(text) from public;
grant execute on function app_private.removal_pending(text) to authenticated;
alter policy studynest_storage_select_member on storage.objects
  using (bucket_id='studynest-private' and
    (app_private.permitted_object(name,false) or app_private.removal_pending(name)));
alter policy studynest_storage_delete_member on storage.objects
  using (bucket_id='studynest-private' and app_private.removal_pending(name));
do $$ begin
  if to_regclass('public.schema_migrations') is not null then
    revoke all on public.schema_migrations from anon,authenticated;
  end if;
end $$;
