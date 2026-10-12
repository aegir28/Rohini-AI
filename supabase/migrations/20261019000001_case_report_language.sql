-- The language a person wants their report in, chosen when the case starts (additive: one column with a default).
-- Existing cases get 'en'. The pipeline role reads it to write the report; nothing else changes.
-- Rollback: supabase/rollback/20261019000001_case_report_language.down.sql
alter table public.cases
  add column report_language text not null default 'en'
  check (report_language in ('en', 'hi', 'hinglish'));

grant select (report_language) on public.cases to app_system;
