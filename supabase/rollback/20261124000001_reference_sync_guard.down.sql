-- Undo 20261124000001_reference_sync_guard.sql. The backend must be on code that does not call these functions first.
drop function if exists public.reference_sync_try_lock();
drop function if exists public.reference_chunks_loaded(text, text);
