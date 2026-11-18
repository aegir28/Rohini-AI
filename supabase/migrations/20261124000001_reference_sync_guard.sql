-- Makes the backend's start-up load of the reference library safe and quick.
-- Before: every start rewrote all passages in one long transaction. Two instances overlapping during a deploy (the old one
-- still running, the new one starting) then blocked each other's rows, hit the statement time limit, crashed and restarted
-- into the same collision (a crash loop on 2026-11-18).
-- Now the backend (1) asks how many passages of this exact library version and embedding model are already loaded and does
-- nothing when they are all there (the normal case), and (2) otherwise takes a database lock so only one instance loads at a
-- time; an instance that does not get the lock skips the load and serves, because the other is loading the same passages.
-- Both are SECURITY DEFINER with an empty search_path, executable by app_system only (the same path as upsert_reference_chunk).
-- Rollback: supabase/rollback/20261124000001_reference_sync_guard.down.sql.

create or replace function public.reference_chunks_loaded(p_library_version text, p_embedding_model text)
returns integer
language sql stable security definer set search_path = '' as $$
  select count(*)::integer from public.reference_chunks c
   where c.library_version = p_library_version and c.embedding_model = p_embedding_model
$$;

create or replace function public.reference_sync_try_lock()
returns boolean
language sql security definer set search_path = '' as $$
  select pg_try_advisory_xact_lock(hashtextextended('rohini.reference_sync', 0))
$$;

revoke all on function public.reference_chunks_loaded(text, text), public.reference_sync_try_lock()
  from public, anon, authenticated, service_role;
grant execute on function public.reference_chunks_loaded(text, text), public.reference_sync_try_lock() to app_system;
