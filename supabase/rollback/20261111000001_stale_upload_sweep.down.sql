-- Reverses 20261111000001_stale_upload_sweep.sql. Unfinished uploads then stay until a person removes them.
drop function if exists public.documents_sweep_stale(interval, integer);
