-- Reverses 20261208000001_case_run_metrics.sql (the recorded numbers are dropped with the table).
drop view if exists public.case_run_metrics_daily;
drop function if exists public.record_case_run_metrics(uuid, jsonb, text, boolean, text, boolean);
drop table if exists public.case_run_metrics;
