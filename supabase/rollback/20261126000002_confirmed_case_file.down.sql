-- Reverses 20261126000002_confirmed_case_file.sql. Every doctor confirmation and correction is dropped; audit_logs
-- rows are append-only and stay. Links, ratings and reports are untouched.
drop function if exists public.admin_list_fact_corrections(integer);
drop function if exists public.case_fact_review_for_case(uuid);
drop function if exists public.case_share_fact_list(text);
drop function if exists public.case_share_fact_overall(text, jsonb);
drop function if exists public.case_share_fact_set(text, text, text, text, text, text);
drop function if exists public.case_share_peek(text);
drop table if exists public.case_share_fact_reviews;
drop table if exists public.case_share_fact_checks;
