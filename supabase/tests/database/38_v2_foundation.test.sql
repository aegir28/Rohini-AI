-- Rohini AI 2.0 foundation (20261201000001): consent records, tutorial flag, the five-profile cap, cases bound to a profile,
-- idempotent case creation, the patient-safe progress feed and the per-analysis follow-up counter.
-- Cross-account isolation is tested for every new table. Synthetic ids only.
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
-- Runs a statement as `uid` and returns the first column of the first row as text (or err:<sqlstate>).
create function tests.val_as(uid uuid, stmt text, as_role text default 'authenticated') returns text
language plpgsql as $$
declare v text;
begin
  perform set_config('role', as_role, true);
  perform set_config('request.jwt.claims', json_build_object('sub', uid, 'role', as_role)::text, true);
  perform set_config('request.jwt.claim.sub', uid::text, true);
  execute stmt into v;
  execute 'reset role';
  return coalesce(v, 'null');
exception when others then
  execute 'reset role';
  return 'err:' || sqlstate;
end $$;
do $$ begin execute format('grant app_system, app_backend to %I', current_user); end $$;

insert into auth.users (id, aud, role, email) values
  ('c4c4c4c4-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'v1@advisorai.test'),
  ('c4c4c4c4-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'v2@advisorai.test');

-- ── 1. consent_records: owner-only, append-only, server-side time ───────────────────────────────
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.consent_records (account_id, version, policy_version)
  values ('c4c4c4c4-0000-4000-8000-000000000001', '2026-12-v1', '2026-12-v1')$$), 'ok:1', 'an account records its own consent');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.consent_records (account_id, version, policy_version)
  values ('c4c4c4c4-0000-4000-8000-000000000001', '2026-12-v1', '2026-12-v1')$$), 'err:23505', 'the same version twice is one record');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.consent_records (account_id, version, policy_version)
  values ('c4c4c4c4-0000-4000-8000-000000000002', '2026-12-v1', '2026-12-v1')$$), 'err:42501', 'nobody records a consent for another account');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.consent_records (account_id, version, policy_version, accepted_at)
  values ('c4c4c4c4-0000-4000-8000-000000000001', '2026-12-v2', '2026-12-v2', now() - interval '1 year')$$), 'err:42501', 'the accepted time cannot be set by the client');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$select 1 from public.consent_records$$), 'ok:1', 'the owner reads their record');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000002', $$select 1 from public.consent_records$$), 'ok:0', 'another account reads none of it (RLS)');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$update public.consent_records set version = 'x'$$), 'err:42501', 'a consent record cannot be edited');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$delete from public.consent_records$$), 'err:42501', 'or deleted');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$select 1 from public.consent_records$$, 'app_system'), 'err:42501', 'the system role has no access');
select is(tests.try_as(null, $$select 1 from public.consent_records$$, 'anon'), 'err:42501', 'anon has no access');
select is(tests.val_as('c4c4c4c4-0000-4000-8000-000000000001', $$select (public.consent_withdraw_all() ->> 'app_consent_cleared')$$), 'true', 'withdrawal runs');
select is(tests.val_as('c4c4c4c4-0000-4000-8000-000000000001', $$select (withdrawn_at is not null)::text from public.consent_records$$), 'true', 'and stamps the consent record as withdrawn (the consent screen shows again)');

-- ── 2. tutorial flag ───────────────────────────────────────────────────────────────────────────
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$update public.profiles set tutorial_completed_at = now() where user_id = 'c4c4c4c4-0000-4000-8000-000000000001'$$), 'ok:1', 'an account marks its tutorial complete');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$update public.profiles set tutorial_completed_at = null where user_id = 'c4c4c4c4-0000-4000-8000-000000000001'$$), 'ok:1', 'and can reset it for a replay');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000002', $$update public.profiles set tutorial_completed_at = now() where user_id = 'c4c4c4c4-0000-4000-8000-000000000001'$$), 'ok:0', 'another account cannot touch it (RLS)');

-- ── 3. five live profiles at most (owner + 4), enforced by the database ─────────────────────────
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$select 1 from public.people where relation = 'self'$$), 'ok:1', 'the account has its own profile');
insert into public.people (id, owner_user_id, display_name, relation, sex, age_years, consent_basis, consent_version, consented_at)
select ('c4c4c4c4-4000-4000-8000-00000000000' || n)::uuid, 'c4c4c4c4-0000-4000-8000-000000000001', 'P' || n, 'other', 'M', 30, 'permission', 'family-v1', now()
  from generate_series(1, 4) n;
select is((select count(*)::int from public.people where owner_user_id = 'c4c4c4c4-0000-4000-8000-000000000001' and deleted_at is null), 5, 'owner + 4 = five live profiles');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.people (owner_user_id, display_name, relation, sex, age_years, consent_basis, consent_version, consented_at)
  values ('c4c4c4c4-0000-4000-8000-000000000001', 'Sixth', 'other', 'M', 30, 'permission', 'family-v1', now())$$), 'err:23514', 'a sixth live profile is refused by the database');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$update public.people set deleted_at = now() where display_name = 'P1'$$), 'ok:1', 'removing one frees a place');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.people (owner_user_id, display_name, relation, sex, age_years, consent_basis, consent_version, consented_at)
  values ('c4c4c4c4-0000-4000-8000-000000000001', 'Replacement', 'other', 'M', 30, 'permission', 'family-v1', now())$$), 'ok:1', 'and a new profile fits');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000002', $$insert into public.people (owner_user_id, display_name, relation, sex, age_years, consent_basis, consent_version, consented_at)
  values ('c4c4c4c4-0000-4000-8000-000000000002', 'Other account first', 'other', 'M', 30, 'permission', 'family-v1', now())$$), 'ok:1', 'the cap is per account');

insert into public.people (id, owner_user_id, display_name, relation, sex, age_years, consent_basis, consent_version, consented_at)
values ('c4c4c4c4-4000-4000-8000-0000000000b1', 'c4c4c4c4-0000-4000-8000-000000000002', 'Their person', 'other', 'F', 33, 'permission', 'family-v1', now());
-- ── 4. every case is bound to one profile of the same account ───────────────────────────────────
insert into public.patients (id, owner_user_id, age_years, sex) values
  ('c4c4c4c4-1000-4000-8000-000000000001', 'c4c4c4c4-0000-4000-8000-000000000001', 40, 'F'),
  ('c4c4c4c4-1000-4000-8000-000000000002', 'c4c4c4c4-0000-4000-8000-000000000002', 41, 'M'),
  ('c4c4c4c4-1000-4000-8000-000000000003', 'c4c4c4c4-0000-4000-8000-000000000001', 42, 'F'),
  ('c4c4c4c4-1000-4000-8000-000000000007', 'c4c4c4c4-0000-4000-8000-000000000001', 46, 'F');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.cases (id, owner_user_id, patient_id, code, concern)
  values ('c4c4c4c4-2000-4000-8000-000000000001', 'c4c4c4c4-0000-4000-8000-000000000001', 'c4c4c4c4-1000-4000-8000-000000000001', 'V2-A1', 'synthetic')$$), 'ok:1', 'a case created with no profile is created');
select is((select (c.person_id = pe.id)::text from public.cases c join public.people pe on pe.owner_user_id = c.owner_user_id and pe.relation = 'self' and pe.deleted_at is null
            where c.id = 'c4c4c4c4-2000-4000-8000-000000000001'), 'true', 'it is bound to the account''s own profile by default');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.cases (id, owner_user_id, patient_id, code, concern, person_id)
  values ('c4c4c4c4-2000-4000-8000-000000000002', 'c4c4c4c4-0000-4000-8000-000000000001', 'c4c4c4c4-1000-4000-8000-000000000003', 'V2-A2', 'synthetic', 'c4c4c4c4-4000-4000-8000-000000000002')$$), 'ok:1', 'a case for a sibling profile of the same account');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.cases (id, owner_user_id, patient_id, code, concern, person_id)
  values ('c4c4c4c4-2000-4000-8000-000000000003', 'c4c4c4c4-0000-4000-8000-000000000001', 'c4c4c4c4-1000-4000-8000-000000000007', 'V2-A3', 'synthetic', 'c4c4c4c4-4000-4000-8000-0000000000b1')$$), 'err:23503', 'a case cannot be bound to another account''s profile');
select is((select is_nullable from information_schema.columns where table_schema = 'public' and table_name = 'cases' and column_name = 'person_id'), 'NO', 'cases.person_id is NOT NULL');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$update public.cases set person_id = (select id from public.people where owner_user_id = 'c4c4c4c4-0000-4000-8000-000000000001' and relation = 'self') where id = 'c4c4c4c4-2000-4000-8000-000000000002'$$), 'err:42501', 'the profile of a case cannot change');
-- composite foreign keys that bind every child to the case (and so to its profile) and to the same owner
select is((select count(*)::int from (values ('documents'), ('workflow_runs'), ('workflow_steps'), ('analysis_artifacts'), ('case_chat_messages'), ('analysis_events'), ('case_chat_allowance')) t(n)
            where exists (select 1 from pg_constraint k
                           where k.contype = 'f' and k.conrelid = ('public.' || t.n)::regclass
                             and array_length(k.conkey, 1) >= 2
                             and exists (select 1 from pg_attribute a where a.attrelid = k.conrelid and a.attnum = any (k.conkey) and a.attname = 'owner_user_id'))), 7,
        'every case child table has a composite foreign key that includes the owner');
select is((select count(*)::int from pg_constraint k where k.contype = 'f' and k.conrelid = 'public.cases'::regclass
            and k.confrelid = 'public.people'::regclass and array_length(k.conkey, 1) = 2), 1, 'cases -> people is a composite (person, owner) key');
-- isolation across accounts and across sibling profiles
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000002', $$select 1 from public.cases where id in ('c4c4c4c4-2000-4000-8000-000000000001', 'c4c4c4c4-2000-4000-8000-000000000002')$$), 'ok:0', 'another account reads none of the first account''s cases');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000002', $$update public.cases set concern = 'hijacked' where id = 'c4c4c4c4-2000-4000-8000-000000000001'$$), 'ok:0', 'and writes none of them');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$select 1 from public.cases where person_id = 'c4c4c4c4-4000-4000-8000-000000000002'$$), 'ok:1', 'a profile''s cases are the ones bound to it (the sibling case)');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$select 1 from public.cases where person_id = 'c4c4c4c4-4000-4000-8000-000000000003'$$), 'ok:0', 'another sibling profile has none of them');

-- idempotent case creation
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.cases (owner_user_id, patient_id, code, concern, request_key)
  values ('c4c4c4c4-0000-4000-8000-000000000001', 'c4c4c4c4-1000-4000-8000-000000000001', 'V2-K1', 'synthetic', 'key-case-0001')$$), 'err:23505', 'a patient row holds one case (existing rule), so reuse a fresh patient row for the key test');
insert into public.patients (id, owner_user_id, age_years, sex) values
  ('c4c4c4c4-1000-4000-8000-000000000004', 'c4c4c4c4-0000-4000-8000-000000000001', 43, 'F'),
  ('c4c4c4c4-1000-4000-8000-000000000005', 'c4c4c4c4-0000-4000-8000-000000000001', 44, 'F'),
  ('c4c4c4c4-1000-4000-8000-000000000006', 'c4c4c4c4-0000-4000-8000-000000000002', 45, 'F');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.cases (owner_user_id, patient_id, code, concern, request_key)
  values ('c4c4c4c4-0000-4000-8000-000000000001', 'c4c4c4c4-1000-4000-8000-000000000004', 'V2-K1', 'synthetic', 'key-case-0001')$$), 'ok:1', 'a case with a request key');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.cases (owner_user_id, patient_id, code, concern, request_key)
  values ('c4c4c4c4-0000-4000-8000-000000000001', 'c4c4c4c4-1000-4000-8000-000000000005', 'V2-K2', 'synthetic', 'key-case-0001')$$), 'err:23505', 'the same key twice never makes a second case');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000002', $$insert into public.cases (owner_user_id, patient_id, code, concern, request_key)
  values ('c4c4c4c4-0000-4000-8000-000000000002', 'c4c4c4c4-1000-4000-8000-000000000006', 'V2-K3', 'synthetic', 'key-case-0001')$$), 'ok:1', 'keys are per account');

-- ── 5. analysis_events: generic codes, owner-readable, written only by the function ─────────────
insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, orchestrator, idempotency_key) values
  ('c4c4c4c4-3000-4000-8000-000000000001', 'c4c4c4c4-0000-4000-8000-000000000001', 'c4c4c4c4-2000-4000-8000-000000000001', 'case_analysis', '1', 'n8n', 'run-key-0001'),
  ('c4c4c4c4-3000-4000-8000-000000000002', 'c4c4c4c4-0000-4000-8000-000000000001', 'c4c4c4c4-2000-4000-8000-000000000001', 'case_analysis', '1', 'n8n', 'run-key-0002');
select is(tests.val_as('c4c4c4c4-0000-4000-8000-000000000001', $$select public.analysis_event_append('c4c4c4c4-3000-4000-8000-000000000001', 'received')::text$$, 'app_system'), '1', 'the system path appends the first event');
select is(tests.val_as('c4c4c4c4-0000-4000-8000-000000000001', $$select public.analysis_event_append('c4c4c4c4-3000-4000-8000-000000000001', 'received')::text$$, 'app_system'), '0', 'the same code twice is stored once (idempotent)');
select is(tests.val_as('c4c4c4c4-0000-4000-8000-000000000001', $$select public.analysis_event_append('c4c4c4c4-3000-4000-8000-000000000001', 'review')::text$$, 'app_system'), '2', 'a later code is appended');
select is(tests.val_as('c4c4c4c4-0000-4000-8000-000000000001', $$select public.analysis_event_append('c4c4c4c4-3000-4000-8000-000000000001', 'history')::text$$, 'app_system'), '0', 'an earlier code never moves progress back');
select is(tests.val_as('c4c4c4c4-0000-4000-8000-000000000001', $$select public.analysis_event_append('c4c4c4c4-3000-4000-8000-000000000001', 'specialist_fanout')::text$$, 'app_system'), 'err:22023', 'an internal stage name is not accepted');
select is(tests.val_as('c4c4c4c4-0000-4000-8000-000000000001', $$select public.analysis_event_append('c4c4c4c4-3000-4000-8000-000000000001', 'ready')::text$$, 'app_system'), '3', 'ready closes the feed');
select is(tests.val_as('c4c4c4c4-0000-4000-8000-000000000001', $$select public.analysis_event_append('c4c4c4c4-3000-4000-8000-000000000001', 'failed')::text$$, 'app_system'), '0', 'nothing follows ready');
select is(tests.val_as('c4c4c4c4-0000-4000-8000-000000000001', $$select public.analysis_event_append('c4c4c4c4-3000-4000-8000-000000000002', 'failed')::text$$, 'app_system'), '1', 'a run can fail from the start');
select is(tests.val_as('c4c4c4c4-0000-4000-8000-000000000001', $$select public.analysis_event_append('c4c4c4c4-3000-4000-8000-000000000002', 'ready')::text$$, 'app_system'), '0', 'and nothing follows failed');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$select public.analysis_event_append('c4c4c4c4-3000-4000-8000-000000000001', 'received')$$), 'err:42501', 'a signed-in client cannot write events');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.analysis_events (run_id, case_id, owner_user_id, seq, stage_code)
  values ('c4c4c4c4-3000-4000-8000-000000000001', 'c4c4c4c4-2000-4000-8000-000000000001', 'c4c4c4c4-0000-4000-8000-000000000001', 9, 'ready')$$), 'err:42501', 'or insert them directly');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$select 1 from public.analysis_events$$), 'ok:4', 'the owner reads their events');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000002', $$select 1 from public.analysis_events$$), 'ok:0', 'another account reads none (RLS)');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$update public.analysis_events set stage_code = 'ready'$$), 'err:42501', 'events cannot be edited');
select is((select count(*)::int from pg_constraint where conrelid = 'public.analysis_events'::regclass and contype = 'c' and pg_get_constraintdef(oid) ~* 'specialist|agent|model|provider|route'), 0, 'the table''s stage codes carry no internal vocabulary');

-- ── 6. follow-up allowance: 20 per analysis, written only by the function ──────────────────────
select is(tests.val_as('c4c4c4c4-0000-4000-8000-000000000001', $$select public.chat_allowance_take('c4c4c4c4-2000-4000-8000-000000000001', 'c4c4c4c4-3000-4000-8000-000000000001', 20)::text$$), '1', 'the first question takes the first of 20');
select is((select used::text from public.case_chat_allowance where case_id = 'c4c4c4c4-2000-4000-8000-000000000001' and run_id = 'c4c4c4c4-3000-4000-8000-000000000001'), '1', 'and is counted in the counter row');
do $$
declare i int; r int;
begin
  perform set_config('role', 'authenticated', true);
  perform set_config('request.jwt.claim.sub', 'c4c4c4c4-0000-4000-8000-000000000001', true);
  for i in 2..20 loop
    r := public.chat_allowance_take('c4c4c4c4-2000-4000-8000-000000000001', 'c4c4c4c4-3000-4000-8000-000000000001', 20);
    assert r = i, format('question %s should be number %s, got %s', i, i, r);
  end loop;
  assert public.chat_allowance_take('c4c4c4c4-2000-4000-8000-000000000001', 'c4c4c4c4-3000-4000-8000-000000000001', 20) = -1, 'the 21st is refused';
  assert public.chat_allowance_take('c4c4c4c4-2000-4000-8000-000000000001', 'c4c4c4c4-3000-4000-8000-000000000001', 20) = -1, 'and stays refused (never resets)';
  -- a new analysis is a new counter; the old one keeps its own count
  assert public.chat_allowance_take('c4c4c4c4-2000-4000-8000-000000000001', 'c4c4c4c4-3000-4000-8000-000000000002', 20) = 1, 'a new analysis starts at 1';
  execute 'reset role';
end $$;
select is((select used::text from public.case_chat_allowance where case_id = 'c4c4c4c4-2000-4000-8000-000000000001' and run_id = 'c4c4c4c4-3000-4000-8000-000000000001'), '20', 'the first analysis stays at 20');
select is(tests.val_as('c4c4c4c4-0000-4000-8000-000000000002', $$select public.chat_allowance_take('c4c4c4c4-2000-4000-8000-000000000001', 'c4c4c4c4-3000-4000-8000-000000000001', 20)::text$$), 'err:42501', 'another account cannot take from this case''s allowance');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$update public.case_chat_allowance set used = 0$$), 'err:42501', 'a client cannot lower the counter');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.case_chat_allowance (case_id, run_id, owner_user_id) values ('c4c4c4c4-2000-4000-8000-000000000001', gen_random_uuid(), 'c4c4c4c4-0000-4000-8000-000000000001')$$), 'err:42501', 'or add a fresh one');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$select 1 from public.case_chat_allowance$$), 'ok:2', 'the owner reads their counters');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000002', $$select 1 from public.case_chat_allowance$$), 'ok:0', 'another account reads none (RLS)');

select * from finish();
rollback;
