-- =============================================================================
-- Migration: 20261226000800_storage_bucket_rls.sql
-- Purpose:   Create private Supabase Storage bucket (studynest-private) and
--            enforce tenant-scoped RLS on storage.objects keyed by workspace_id.
-- Rollback:  Additive migration. Forward-fix preferred.
-- =============================================================================

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values (
  'studynest-private',
  'studynest-private',
  false,
  26214400,
  array[
    'application/pdf',
    'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'text/plain',
    'text/markdown'
  ]
)
on conflict (id) do update
  set public = false,
      file_size_limit = excluded.file_size_limit,
      allowed_mime_types = excluded.allowed_mime_types;

-- Path format: private/{workspace_uuid}/documents/{document_uuid}/{revision_uuid}/original
drop policy if exists studynest_storage_select_member on storage.objects;
create policy studynest_storage_select_member on storage.objects
  for select to authenticated
  using (
    bucket_id = 'studynest-private'
    and (storage.foldername(name))[1] = 'private'
    and app_private.is_active_member(((storage.foldername(name))[2])::uuid)
  );

drop policy if exists studynest_storage_insert_member on storage.objects;
create policy studynest_storage_insert_member on storage.objects
  for insert to authenticated
  with check (
    bucket_id = 'studynest-private'
    and (storage.foldername(name))[1] = 'private'
    and app_private.is_active_member(((storage.foldername(name))[2])::uuid)
  );

drop policy if exists studynest_storage_delete_member on storage.objects;
create policy studynest_storage_delete_member on storage.objects
  for delete to authenticated
  using (
    bucket_id = 'studynest-private'
    and (storage.foldername(name))[1] = 'private'
    and app_private.is_active_member(((storage.foldername(name))[2])::uuid)
  );
