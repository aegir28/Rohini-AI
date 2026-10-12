-- Reverses 20261019000001_case_report_language.sql. Run manually; it drops only the language column.
alter table public.cases drop column if exists report_language;
