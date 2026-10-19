-- Family members: one account can look after a few people. A `people` row is the account owner ("self") or someone
-- they care for (parent, spouse, child, sibling, other); a case belongs to exactly one person, and the case's frozen
-- demographic snapshot (the `patients` row) is taken from THAT person, never from the account owner.
-- Additive only. Owner-only RLS. Rollback: supabase/rollback/20261028000001_family_people.down.sql.
--   * people: soft delete only (deleted_at); no client DELETE privilege. At most one live "self" per owner.
--     The cap on how many others one account may add is a config value enforced by the API; the database keeps an
--     absolute backstop against abuse.
--   * Adding someone else needs the owner's consent, stored with its version and time: "permission" to share the
--     person's health information, or "guardian" when the person is a minor. The consent columns are not updatable.
--   * cases.person_id (nullable: a case made before this migration is backfilled to the owner's "self" person).
--     Once set it never changes, and it must point at one of the SAME owner's people (composite foreign key).
--   * patients.pregnancy_status joins the frozen snapshot.
-- The system (orchestration) role gets NO access to people: names and relations never reach the pipeline.

create table public.people (
  id              uuid primary key default gen_random_uuid(),
  owner_user_id   uuid not null default auth.uid() references auth.users (id) on delete cascade,
  display_name    text not null check (char_length(btrim(display_name)) between 1 and 40),
  relation        text not null check (relation in ('self', 'parent', 'spouse', 'child', 'sibling', 'other')),
  sex             text check (sex is null or sex in ('F', 'M', 'X')),
  date_of_birth   date check (date_of_birth is null or (date_of_birth <= current_date and date_of_birth >= date '1900-01-01')),
  age_years       smallint check (age_years is null or age_years between 0 and 120),
  age_months      smallint check (age_months is null or age_months between 0 and 11),
  -- When age_years was told (used to move an approximate age on as time passes). Null when a date of birth is given.
  age_updated_at  timestamptz,
  pregnancy_status text check (pregnancy_status is null or pregnancy_status in ('pregnant', 'not_pregnant', 'unknown')),
  consent_basis   text check (consent_basis is null or consent_basis in ('permission', 'guardian')),
  consent_version text check (consent_version is null or consent_version ~ '^[A-Za-z0-9._-]{1,40}$'),
  consented_at    timestamptz,
  request_key     text check (request_key is null or request_key ~ '^[A-Za-z0-9_.:-]{8,128}$'),
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now(),
  deleted_at      timestamptz,
  constraint people_id_owner_key unique (id, owner_user_id),
  constraint people_request_key_key unique (owner_user_id, request_key),
  constraint people_pregnancy_needs_sex check (pregnancy_status is null or sex in ('F', 'X')),
  constraint people_self_has_no_consent_others_must check (
    relation = 'self'
    or (consent_basis is not null and consent_version is not null and consented_at is not null)),
  -- Someone else always has a sex and an age (or date of birth); the owner's own row may still be incomplete.
  constraint people_other_is_complete check (
    relation = 'self' or (sex is not null and (date_of_birth is not null or age_years is not null)))
);
create unique index people_one_live_self_idx on public.people (owner_user_id) where relation = 'self' and deleted_at is null;
create index people_owner_idx on public.people (owner_user_id, created_at);

create or replace function app_private.people_guard() returns trigger
language plpgsql set search_path = '' as $$
begin
  if tg_op = 'INSERT' then
    -- An absolute backstop (deleted rows count); the real, configurable cap is enforced by the API.
    if (select count(*) from public.people p where p.owner_user_id = new.owner_user_id) >= 20 then
      raise exception 'too many people for one account' using errcode = '54000';
    end if;
    return new;
  end if;
  if new.relation is distinct from old.relation or new.consent_basis is distinct from old.consent_basis
     or new.consent_version is distinct from old.consent_version or new.consented_at is distinct from old.consented_at then
    raise exception 'relation and consent cannot change' using errcode = '42501';
  end if;
  if old.deleted_at is not null and new.deleted_at is distinct from old.deleted_at then
    raise exception 'a removed person cannot be brought back' using errcode = '42501';
  end if;
  if new.relation = 'self' and new.deleted_at is not null then
    raise exception 'your own entry cannot be removed' using errcode = '42501';
  end if;
  new.updated_at = now();
  return new;
end $$;
revoke all on function app_private.people_guard() from public;
create trigger people_guard_insert before insert on public.people for each row execute function app_private.people_guard();
create trigger people_guard_update before update on public.people for each row execute function app_private.people_guard();

alter table public.people enable row level security;
alter table public.people force row level security;
revoke all on public.people from public, anon, authenticated, service_role;
grant select, insert on public.people to authenticated;
grant update (display_name, sex, date_of_birth, age_years, age_months, age_updated_at, pregnancy_status, deleted_at)
  on public.people to authenticated;
create policy people_select_own on public.people for select to authenticated
  using (owner_user_id = (select auth.uid()));
create policy people_insert_own on public.people for insert to authenticated
  with check (owner_user_id = (select auth.uid()));
create policy people_update_own on public.people for update to authenticated
  using (owner_user_id = (select auth.uid())) with check (owner_user_id = (select auth.uid()));

-- ── a case belongs to one person; the snapshot carries pregnancy ───────────────────────────────────
alter table public.cases add column if not exists person_id uuid;
alter table public.cases
  add constraint cases_person_same_owner foreign key (person_id, owner_user_id)
    references public.people (id, owner_user_id);
create index cases_person_idx on public.cases (person_id) where person_id is not null;

create or replace function app_private.cases_person_fixed() returns trigger
language plpgsql set search_path = '' as $$
begin
  if old.person_id is not null and new.person_id is distinct from old.person_id then
    raise exception 'the person of a case cannot change' using errcode = '42501';
  end if;
  return new;
end $$;
revoke all on function app_private.cases_person_fixed() from public;
create trigger cases_person_fixed before update on public.cases
  for each row execute function app_private.cases_person_fixed();

alter table public.patients add column if not exists pregnancy_status text;
alter table public.patients
  add constraint patients_pregnancy_check check (pregnancy_status is null or pregnancy_status in ('pregnant', 'not_pregnant', 'unknown'));

create or replace function app_private.patients_snapshot_frozen() returns trigger
language plpgsql set search_path = '' as $$
begin
  if new.age_years is distinct from old.age_years
     or new.age_months is distinct from old.age_months
     or new.age_group is distinct from old.age_group
     or new.pregnancy_status is distinct from old.pregnancy_status
     or new.sex is distinct from old.sex then
    raise exception 'the demographic snapshot of a case is frozen' using errcode = '42501';
  end if;
  return new;
end $$;
grant select (pregnancy_status) on public.patients to app_system;

-- A new account gets its own entry as soon as its profile exists (the account-creation trigger makes the profile).
create or replace function app_private.profiles_make_self_person() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.people (owner_user_id, display_name, relation, sex, age_years, age_months, age_updated_at)
  values (new.user_id, 'Me', 'self', new.patient_sex, new.patient_age_years, new.patient_age_months,
          case when new.patient_age_years is null then null else now() end)
  on conflict do nothing;
  return new;
end $$;
revoke all on function app_private.profiles_make_self_person() from public;
create trigger profiles_make_self_person after insert on public.profiles
  for each row execute function app_private.profiles_make_self_person();

-- ── backfill: every existing account gets a "self" person from its saved profile; existing cases link to it ──
insert into public.people (owner_user_id, display_name, relation, sex, age_years, age_months, age_updated_at)
select p.user_id, 'Me', 'self', p.patient_sex, p.patient_age_years, p.patient_age_months,
       case when p.patient_age_years is null then null else coalesce(p.patient_profile_updated_at, now()) end
  from public.profiles p
 where not exists (select 1 from public.people x
                    where x.owner_user_id = p.user_id and x.relation = 'self' and x.deleted_at is null);
-- The backfill must not move any case to the top of "recent": its updated_at trigger is paused for this one statement.
alter table public.cases disable trigger cases_set_updated_at;
update public.cases c set person_id = pe.id
  from public.people pe
 where pe.owner_user_id = c.owner_user_id and pe.relation = 'self' and pe.deleted_at is null and c.person_id is null;
alter table public.cases enable trigger cases_set_updated_at;
