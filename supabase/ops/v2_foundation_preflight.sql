-- PRE-FLIGHT for supabase/migrations/20261201000001_v2_foundation.sql (read-only: it changes nothing).
--
-- Run it on the database that is ABOUT TO RECEIVE 20261201000001, before applying it. Section 4 of that migration binds every
-- case to its owner's own profile (a public.people row with relation = 'self') and then runs
--     alter table public.cases alter column person_id set not null;
-- The backfill makes the self profile from the owner's public.profiles row. A case whose owner has NO profiles row (and no live
-- self profile already) is left with person_id null, and the SET NOT NULL then fails: the whole migration rolls back, nothing is
-- half-applied, but the release is blocked. Profiles rows are normally created at sign-up (trigger on auth.users), so the
-- expected result is 0 blocked cases.
--
-- Reading the result:
--   blocked_cases = 0                      safe to apply.
--   blocked_cases > 0                      first run supabase/ops/v2_foundation_backfill_profiles.sql (it adds the missing profiles
--                                          rows, nothing else), re-run this check, then apply the migration.
--
-- Run:  psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f supabase/ops/v2_foundation_preflight.sql

-- 1. the number that decides it
select count(*) as blocked_cases
  from public.cases c
 where c.person_id is null
   and not exists (select 1 from public.profiles p where p.user_id = c.owner_user_id)
   and not exists (select 1 from public.people pe
                    where pe.owner_user_id = c.owner_user_id and pe.relation = 'self' and pe.deleted_at is null);

-- 2. which owners (ids only; no names or content), so they can be looked at before anything is changed
select c.owner_user_id, count(*) as cases
  from public.cases c
 where c.person_id is null
   and not exists (select 1 from public.profiles p where p.user_id = c.owner_user_id)
   and not exists (select 1 from public.people pe
                    where pe.owner_user_id = c.owner_user_id and pe.relation = 'self' and pe.deleted_at is null)
 group by c.owner_user_id
 order by cases desc
 limit 100;

-- 3. context: every case still without a profile (these are bound by the migration itself), and the number of cases in all
select count(*) filter (where c.person_id is null) as cases_without_profile_yet, count(*) as cases_total from public.cases c;
