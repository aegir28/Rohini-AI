-- A case knows whether it is about someone other than the person using the app (additive).
--   * cases.for_someone_else: true when the case's person is NOT the account owner ("self"). Set once, when the case is
--     created, from the person the case belongs to; existing cases are backfilled from their person.
--   * It is a yes/no flag and nothing else: the pipeline (app_system) may read it so reports and questions can speak
--     about "the patient" instead of "I". The relation (parent, spouse, ...), the name and everything else in
--     public.people stay out of the pipeline's reach: names and relations never reach a prompt, and the system role
--     still has no access to public.people (tests/database/24_people.test.sql).
--   * Like person_id, it cannot change after the case is created (a trigger, because users hold table-wide UPDATE on
--     cases; nobody, the owner included, can flip it afterwards).
-- Rollback: supabase/rollback/20261109000001_case_for_someone_else.down.sql

alter table public.cases add column for_someone_else boolean not null default false;

-- Backfill: a case whose person is someone the owner looks after (not "self").
update public.cases c
   set for_someone_else = true
  from public.people pe
 where pe.id = c.person_id and pe.owner_user_id = c.owner_user_id and pe.relation <> 'self';

create trigger cases_for_someone_else_immutable
  before update of for_someone_else on public.cases
  for each row execute function app_private.enforce_immutable_column('for_someone_else');

grant select, insert (for_someone_else) on public.cases to authenticated;
grant select (for_someone_else) on public.cases to app_system;
