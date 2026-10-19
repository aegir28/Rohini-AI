drop trigger if exists profiles_make_self_person on public.profiles;
drop function if exists app_private.profiles_make_self_person();
-- Reverses 20261028000001_family_people.sql. People and the case-to-person links are dropped with their data;
-- the cases themselves are untouched.
drop trigger if exists cases_person_fixed on public.cases;
drop function if exists app_private.cases_person_fixed();
alter table public.cases drop constraint if exists cases_person_same_owner;
drop index if exists public.cases_person_idx;
alter table public.cases drop column if exists person_id;
drop table if exists public.people;
drop function if exists app_private.people_guard();
revoke select (pregnancy_status) on public.patients from app_system;
create or replace function app_private.patients_snapshot_frozen() returns trigger
language plpgsql set search_path = '' as $$
begin
  if new.age_years is distinct from old.age_years
     or new.age_months is distinct from old.age_months
     or new.age_group is distinct from old.age_group
     or new.sex is distinct from old.sex then
    raise exception 'the demographic snapshot of a case is frozen' using errcode = '42501';
  end if;
  return new;
end $$;
alter table public.patients drop constraint if exists patients_pregnancy_check;
alter table public.patients drop column if exists pregnancy_status;
