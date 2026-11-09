-- Reverses 20261109000001_case_for_someone_else.sql.
drop trigger if exists cases_for_someone_else_immutable on public.cases;
alter table public.cases drop column if exists for_someone_else;
