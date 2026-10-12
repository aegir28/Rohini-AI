-- Reverses 20261020000001_reanalysis_and_error_reports.sql.
drop function if exists public.admin_error_stats(int);
drop function if exists public.admin_mark_error_report(uuid, text, text);
drop function if exists public.admin_list_error_reports(int);
drop function if exists public.admin_add_error_report(uuid, uuid, uuid, text, text, text);
drop table if exists public.error_reports;
alter table public.workflow_runs drop column if exists user_note, drop column if exists reanalysis_mode;
