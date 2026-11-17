-- Clean-up of uploads that were started and never finished.
-- ADDITIVE: one function; nothing existing is edited. Rollback: supabase/rollback/20261111000001_stale_upload_sweep.down.sql.
-- A person asks for an upload link (a `pending_upload` row) and then closes the app. The row, and any half-sent file
-- in private storage, would stay for ever. This function, run by the backend's system role (app_system) every few
-- minutes, deletes `pending_upload` rows older than the given age (never younger than 15 minutes, so a slow upload on a
-- bad network is never cut off) and returns their storage identifiers so the backend can delete the objects too.
-- It touches ONLY pending_upload rows: a document the person can see (ready, needs_attention, duplicate, ...) is never
-- deleted. No table privilege is granted to app_system; it can only call this function.

create or replace function public.documents_sweep_stale(p_older_than interval, p_limit integer default 200)
returns table (owner_user_id uuid, case_id uuid, document_id uuid)
language sql security definer set search_path = '' as $$
  with doomed as (
    select d.id
      from public.documents d
     where d.status = 'pending_upload'
       and d.created_at < now() - greatest(p_older_than, interval '15 minutes')
     order by d.created_at
     limit greatest(least(p_limit, 1000), 1)
     for update skip locked
  )
  delete from public.documents d
   using doomed
   where d.id = doomed.id and d.status = 'pending_upload'
  returning d.owner_user_id, d.case_id, d.id
$$;
revoke all on function public.documents_sweep_stale(interval, integer) from public, anon, authenticated, service_role;
grant execute on function public.documents_sweep_stale(interval, integer) to app_system;
