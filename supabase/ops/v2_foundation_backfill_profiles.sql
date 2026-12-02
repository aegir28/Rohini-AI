-- ONE-TIME OPERATIONS STEP (not a migration): add the missing public.profiles rows that would block
-- 20261201000001_v2_foundation.sql (see supabase/ops/v2_foundation_preflight.sql).
--
-- Run it ONLY when the pre-flight reports blocked_cases > 0, as the database owner, BEFORE applying 20261201000001.
-- It inserts a bare profiles row (user_id only; every other column takes its default: no consent recorded, so the person is asked
-- again; no age or sex) for each owner that has cases but no profile. It changes no other table and no existing row, is safe to
-- run twice, and reads the result back inside the same transaction: it raises an error (and rolls everything back) if any case
-- is still blocked afterwards.
-- Undo: delete from public.profiles where user_id in (<the ids the insert printed>) and consented_at is null and created_at >= <run time>;
-- (a bare row has nothing else in it, so removing it loses nothing).

begin;

with added as (
  insert into public.profiles (user_id)
  select distinct c.owner_user_id
    from public.cases c
   where c.person_id is null
     and not exists (select 1 from public.profiles p where p.user_id = c.owner_user_id)
  on conflict (user_id) do nothing
  returning user_id
)
select user_id as profile_added_for from added;

do $$
declare n integer;
begin
  select count(*) into n
    from public.cases c
   where c.person_id is null
     and not exists (select 1 from public.profiles p where p.user_id = c.owner_user_id)
     and not exists (select 1 from public.people pe
                      where pe.owner_user_id = c.owner_user_id and pe.relation = 'self' and pe.deleted_at is null);
  if n <> 0 then
    raise exception 'still % case(s) whose owner has no profile; nothing was changed', n;
  end if;
end $$;

commit;
