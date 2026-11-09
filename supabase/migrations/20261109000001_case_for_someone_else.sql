-- A case knows whether it is about someone other than the person using the app (additive).
--   * cases.for_someone_else: true when the case's person is NOT the account owner ("self"). The DATABASE sets it, once,
--     when the case is created (a trigger reads the case's person), so the application never has to know the column
--     exists: the same code works before and after this migration. Existing cases are backfilled from their person.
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

create function app_private.set_case_for_someone_else() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  new.for_someone_else := coalesce(
    (select pe.relation <> 'self' from public.people pe
      where pe.id = new.person_id and pe.owner_user_id = new.owner_user_id), false);
  return new;
end $$;

create trigger cases_set_for_someone_else
  before insert on public.cases
  for each row execute function app_private.set_case_for_someone_else();

create trigger cases_for_someone_else_immutable
  before update of for_someone_else on public.cases
  for each row execute function app_private.enforce_immutable_column('for_someone_else');

grant select (for_someone_else) on public.cases to app_system;
