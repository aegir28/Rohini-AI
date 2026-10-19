-- people (family members): owner-only RLS, consent, the live-self rule, soft delete, the case link, the frozen snapshot.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

create schema tests;
create function tests.try_as(uid uuid, stmt text, as_role text default 'authenticated') returns text
language plpgsql as $$
declare n bigint;
begin
  perform set_config('role', as_role, true);
  perform set_config('request.jwt.claims',
                     case when uid is null then '' else json_build_object('sub', uid, 'role', as_role)::text end, true);
  perform set_config('request.jwt.claim.sub', coalesce(uid::text, ''), true);
  execute stmt;
  get diagnostics n = row_count;
  execute 'reset role';
  return 'ok:' || n;
exception when others then
  execute 'reset role';
  return 'err:' || sqlstate;
end $$;
do $$ begin execute format('grant app_system, app_backend to %I', current_user); end $$;

insert into auth.users (id, aud, role, email) values
  ('c3c3c3c3-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'f1@advisorai.test'),
  ('c3c3c3c3-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'f2@advisorai.test');

-- ── backfill rule: a self person from the saved profile, and existing cases linked to it ────────
update public.profiles set patient_age_years = 30, patient_sex = 'F', patient_profile_updated_at = now()
 where user_id = 'c3c3c3c3-0000-4000-8000-000000000001';
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$insert into public.people (owner_user_id, display_name, relation, sex, age_years)
  values ('c3c3c3c3-0000-4000-8000-000000000001', 'Me', 'self', 'F', 30)$$), 'ok:1', 'the owner has an own entry');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$insert into public.people (owner_user_id, display_name, relation, sex, age_years)
  values ('c3c3c3c3-0000-4000-8000-000000000001', 'Me again', 'self', 'F', 30)$$), 'err:23505', 'only one live own entry');

-- ── adding someone else: consent is required and stored; the system role has no access ──────────
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$insert into public.people (owner_user_id, display_name, relation, sex, age_years)
  values ('c3c3c3c3-0000-4000-8000-000000000001', 'Papa', 'parent', 'M', 71)$$), 'err:23514', 'someone else needs the consent tick');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$insert into public.people (owner_user_id, display_name, relation, sex, age_years, consent_basis, consent_version, consented_at)
  values ('c3c3c3c3-0000-4000-8000-000000000001', 'Papa', 'parent', 'M', 71, 'permission', 'family-v1', now())$$), 'ok:1', 'with the tick (version and time stored) it works');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$insert into public.people (owner_user_id, display_name, relation, sex, consent_basis, consent_version, consented_at)
  values ('c3c3c3c3-0000-4000-8000-000000000001', 'Maa', 'parent', 'F', 'permission', 'family-v1', now())$$), 'err:23514', 'someone else needs an age or a date of birth');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$insert into public.people (owner_user_id, display_name, relation, sex, age_years, pregnancy_status, consent_basis, consent_version, consented_at)
  values ('c3c3c3c3-0000-4000-8000-000000000001', 'Bhai', 'sibling', 'M', 30, 'pregnant', 'permission', 'family-v1', now())$$), 'err:23514', 'pregnancy status only for a woman');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$insert into public.people (owner_user_id, display_name, relation, sex, age_years, consent_basis, consent_version, consented_at)
  values ('c3c3c3c3-0000-4000-8000-000000000001', 'Friend', 'friend', 'M', 30, 'permission', 'family-v1', now())$$), 'err:23514', 'the relation is one of the known ones');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$select 1 from public.people$$, 'app_system'), 'err:42501', 'the system role cannot read people (names never reach the pipeline)');
select is(tests.try_as(null, $$select 1 from public.people$$, 'anon'), 'err:42501', 'anon has no access');

-- ── owner-only ──────────────────────────────────────────────────────────────────────────────────
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000002', $$select 1 from public.people$$), 'ok:0', 'another account sees no one');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000002', $$update public.people set display_name = 'mine' where owner_user_id = 'c3c3c3c3-0000-4000-8000-000000000001'$$), 'ok:0', 'another account changes no one (RLS hides the rows)');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000002', $$insert into public.people (owner_user_id, display_name, relation, sex, age_years, consent_basis, consent_version, consented_at)
  values ('c3c3c3c3-0000-4000-8000-000000000001', 'Planted', 'other', 'M', 30, 'permission', 'family-v1', now())$$), 'err:42501', 'nobody can add a person to another account');

-- ── what the owner can and cannot change ────────────────────────────────────────────────────────
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$update public.people set display_name = 'Papa ji' where display_name = 'Papa'$$), 'ok:1', 'the name can be edited');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$update public.people set relation = 'child' where display_name = 'Papa ji'$$), 'err:42501', 'the relation cannot be edited (no column privilege)');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$update public.people set consent_basis = 'guardian' where display_name = 'Papa ji'$$), 'err:42501', 'the consent cannot be edited');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$delete from public.people$$), 'err:42501', 'no hard delete');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$update public.people set deleted_at = now() where relation = 'self'$$), 'err:42501', 'the own entry cannot be removed');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$update public.people set deleted_at = now() where display_name = 'Papa ji'$$), 'ok:1', 'someone else can be removed (soft)');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$update public.people set deleted_at = null where display_name = 'Papa ji'$$), 'err:42501', 'a removed person is not brought back');

-- ── the case link: same owner only, never changes once set; the snapshot carries pregnancy and is frozen ──
insert into public.people (id, owner_user_id, display_name, relation, sex, age_years, consent_basis, consent_version, consented_at) values
  ('c3c3c3c3-4000-4000-8000-000000000002', 'c3c3c3c3-0000-4000-8000-000000000002', 'Theirs', 'other', 'F', 40, 'permission', 'family-v1', now());
insert into public.people (id, owner_user_id, display_name, relation, sex, age_years, consent_basis, consent_version, consented_at) values
  ('c3c3c3c3-4000-4000-8000-000000000001', 'c3c3c3c3-0000-4000-8000-000000000001', 'Maa', 'parent', 'F', 60, 'permission', 'family-v1', now());
insert into public.patients (id, owner_user_id, age_years, sex, pregnancy_status) values
  ('c3c3c3c3-1000-4000-8000-000000000001', 'c3c3c3c3-0000-4000-8000-000000000001', 60, 'F', 'not_pregnant');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$insert into public.cases (id, owner_user_id, patient_id, code, concern, person_id)
  values ('c3c3c3c3-2000-4000-8000-000000000001', 'c3c3c3c3-0000-4000-8000-000000000001', 'c3c3c3c3-1000-4000-8000-000000000001', 'FM-A1', 'synthetic', 'c3c3c3c3-4000-4000-8000-000000000002')$$), 'err:23503', 'a case cannot point at someone else''s person (composite foreign key)');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$insert into public.cases (id, owner_user_id, patient_id, code, concern, person_id)
  values ('c3c3c3c3-2000-4000-8000-000000000001', 'c3c3c3c3-0000-4000-8000-000000000001', 'c3c3c3c3-1000-4000-8000-000000000001', 'FM-A1', 'synthetic', 'c3c3c3c3-4000-4000-8000-000000000001')$$), 'ok:1', 'a case for one of the owner''s people');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$update public.cases set person_id = null where id = 'c3c3c3c3-2000-4000-8000-000000000001'$$), 'err:42501', 'the person of a case cannot change');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$update public.patients set pregnancy_status = 'pregnant' where id = 'c3c3c3c3-1000-4000-8000-000000000001'$$), 'err:42501', 'the pregnancy status is frozen with the snapshot');
select is(tests.try_as('c3c3c3c3-0000-4000-8000-000000000001', $$update public.patients set sex = 'M' where id = 'c3c3c3c3-1000-4000-8000-000000000001'$$), 'err:42501', 'and so are age and sex');

select * from finish();
rollback;
