-- Reverses 20261022000001_case_title_source.sql.
drop function if exists public.set_auto_case_title(uuid, text);
alter table public.cases drop column if exists title_source;
