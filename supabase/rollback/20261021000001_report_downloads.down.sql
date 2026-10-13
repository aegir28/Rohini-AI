-- Reverses 20261021000001_report_downloads.sql.
drop function if exists public.admin_run_artifacts(uuid);
drop function if exists public.admin_list_report_downloads(int);
drop function if exists public.record_report_download(uuid, uuid, uuid, int, text);
drop table if exists public.report_downloads;
