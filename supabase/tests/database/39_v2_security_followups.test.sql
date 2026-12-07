-- Rohini AI 2.0 security follow-ups (20261201000002): the follow-up limit is fixed in the database and the analysis must be
-- the case's own; the data export leaves out the internal pipeline workings; a case finds or makes its owner's profile.
-- Synthetic ids only.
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
  ('d5d5d5d5-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'f1@advisorai.test'),
  ('d5d5d5d5-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'f2@advisorai.test'),
  ('d5d5d5d5-0000-4000-8000-000000000003', 'authenticated', 'authenticated', 'f3@advisorai.test');
insert into public.patients (id, owner_user_id, age_years, sex) values
  ('d5d5d5d5-1000-4000-8000-000000000001', 'd5d5d5d5-0000-4000-8000-000000000001', 40, 'F'),
  ('d5d5d5d5-1000-4000-8000-000000000002', 'd5d5d5d5-0000-4000-8000-000000000002', 41, 'M'),
  ('d5d5d5d5-1000-4000-8000-000000000003', 'd5d5d5d5-0000-4000-8000-000000000003', 42, 'M');
insert into public.cases (id, owner_user_id, patient_id, code, concern) values
  ('d5d5d5d5-2000-4000-8000-000000000001', 'd5d5d5d5-0000-4000-8000-000000000001', 'd5d5d5d5-1000-4000-8000-000000000001', 'F-A1', 'synthetic'),
  ('d5d5d5d5-2000-4000-8000-000000000002', 'd5d5d5d5-0000-4000-8000-000000000002', 'd5d5d5d5-1000-4000-8000-000000000002', 'F-B1', 'synthetic');
insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, orchestrator, idempotency_key) values
  ('d5d5d5d5-3000-4000-8000-000000000001', 'd5d5d5d5-0000-4000-8000-000000000001', 'd5d5d5d5-2000-4000-8000-000000000001', 'case_analysis', '1', 'n8n', 'fu-key-0001'),
  ('d5d5d5d5-3000-4000-8000-000000000002', 'd5d5d5d5-0000-4000-8000-000000000001', 'd5d5d5d5-2000-4000-8000-000000000001', 'second_opinion', '1', 'n8n', 'fu-key-0002'),
  ('d5d5d5d5-3000-4000-8000-000000000003', 'd5d5d5d5-0000-4000-8000-000000000002', 'd5d5d5d5-2000-4000-8000-000000000002', 'case_analysis', '1', 'n8n', 'fu-key-0003');

-- ── 1. the follow-up limit is the database's, not the caller's ─────────────────────────────────
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select public.chat_allowance_take('d5d5d5d5-2000-4000-8000-000000000001', 'd5d5d5d5-3000-4000-8000-000000000001', 20)::text$$), '1', 'the owner takes the first follow-up of their own analysis');
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select public.chat_allowance_take('d5d5d5d5-2000-4000-8000-000000000001', gen_random_uuid(), 20)::text$$), 'err:42501', 'an analysis that is not the case''s own cannot be named (no fresh allowance can be minted)');
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select public.chat_allowance_take('d5d5d5d5-2000-4000-8000-000000000001', 'd5d5d5d5-3000-4000-8000-000000000002', 20)::text$$), 'err:42501', 'a second-opinion run is not a case analysis');
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select public.chat_allowance_take('d5d5d5d5-2000-4000-8000-000000000001', 'd5d5d5d5-3000-4000-8000-000000000003', 20)::text$$), 'err:42501', 'nor is another account''s analysis');
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select public.chat_allowance_take('d5d5d5d5-2000-4000-8000-000000000001', null, 20)::text$$), '1', 'the "analysis not known" counter still works (its own row)');
update public.case_chat_allowance set used = 19 where case_id = 'd5d5d5d5-2000-4000-8000-000000000001' and run_id = 'd5d5d5d5-3000-4000-8000-000000000001';
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select public.chat_allowance_take('d5d5d5d5-2000-4000-8000-000000000001', 'd5d5d5d5-3000-4000-8000-000000000001', 20)::text$$), '20', 'the 20th is the last');
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select public.chat_allowance_take('d5d5d5d5-2000-4000-8000-000000000001', 'd5d5d5d5-3000-4000-8000-000000000001', 20)::text$$), '-1', 'the 21st is refused');
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000002', $$select public.chat_allowance_take('d5d5d5d5-2000-4000-8000-000000000001', 'd5d5d5d5-3000-4000-8000-000000000001', 20)::text$$), 'err:42501', 'another account still cannot take from this case');
select is(has_function_privilege('anon', 'public.chat_allowance_take(uuid,uuid,integer)', 'execute'), false, 'anon cannot run it');
select is(has_function_privilege('app_system', 'public.chat_allowance_take(uuid,uuid,integer)', 'execute'), false, 'nor the system role');

select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select public.chat_allowance_take('d5d5d5d5-2000-4000-8000-000000000001', null, 1000000)::text$$), '2', 'asking for a huge limit does not raise it (the nil counter was at 1, this is its second)');
update public.case_chat_allowance set used = 20 where case_id = 'd5d5d5d5-2000-4000-8000-000000000001' and run_id = '00000000-0000-0000-0000-000000000000';
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select public.chat_allowance_take('d5d5d5d5-2000-4000-8000-000000000001', null, 1000000)::text$$), '-1', 'a limit of a million is still 20');
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select public.chat_allowance_take('d5d5d5d5-2000-4000-8000-000000000001', 'd5d5d5d5-3000-4000-8000-000000000001', 5)::text$$), '-1', 'a caller may ask for a lower limit (this analysis is already past 5)');

-- ── 2. the data export: the person's own data, not the internal workings ──────────────────────────
insert into public.analysis_artifacts (owner_user_id, case_id, run_id, kind, key, schema_version, status, payload) values
  ('d5d5d5d5-0000-4000-8000-000000000001', 'd5d5d5d5-2000-4000-8000-000000000001', 'd5d5d5d5-3000-4000-8000-000000000001', 'case_report', '-', 'case_report.v3', 'ok', '{"in_short": []}'),
  ('d5d5d5d5-0000-4000-8000-000000000001', 'd5d5d5d5-2000-4000-8000-000000000001', 'd5d5d5d5-3000-4000-8000-000000000001', 'specialist', 'cardiology', 'x.v1', 'ok', '{"perspective": "INTERNAL-PERSPECTIVE"}'),
  ('d5d5d5d5-0000-4000-8000-000000000001', 'd5d5d5d5-2000-4000-8000-000000000001', 'd5d5d5d5-3000-4000-8000-000000000001', 'synthesis', '-', 'x.v1', 'ok', '{"synthesis": "INTERNAL-SYNTHESIS"}'),
  ('d5d5d5d5-0000-4000-8000-000000000001', 'd5d5d5d5-2000-4000-8000-000000000001', 'd5d5d5d5-3000-4000-8000-000000000001', 'trace', '-', 'x.v1', 'ok', '{"trace": "INTERNAL-TRACE"}');
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select (public.export_my_data() ? 'cases')::text$$), 'true', 'the export still carries the person''s cases');
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select (public.export_my_data() ?| array['analysis_runs', 'analysis_steps', 'ai_usage'])::text$$), 'false', 'but not the run records, step lists or model usage');
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select (public.export_my_data() ?& array['profile', 'people', 'documents', 'consent_records', 'chat_messages', 'follow_up_counters', 'credit_ledger', 'credit_orders', 'progress_events'])::text$$), 'true', 'and everything of the person''s own is still there');
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select (jsonb_array_length(public.export_my_data() -> 'reports_and_results'))::text$$), '1', 'only the patient-visible report is exported');
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000001', $$select (public.export_my_data()::text ~ 'INTERNAL-(PERSPECTIVE|SYNTHESIS|TRACE)')::text$$), 'false', 'no perspective, synthesis or trace text');
select is(tests.val_as('d5d5d5d5-0000-4000-8000-000000000002', $$select (public.export_my_data()::text ~ 'INTERNAL-|d5d5d5d5-2000-4000-8000-000000000001')::text$$), 'false', 'another account''s export holds none of it');

-- ── 3. a case never goes without a profile, even when the owner has no profiles row ───────────────
delete from public.people where owner_user_id = 'd5d5d5d5-0000-4000-8000-000000000003';
delete from public.profiles where user_id = 'd5d5d5d5-0000-4000-8000-000000000003';
select is(tests.try_as('d5d5d5d5-0000-4000-8000-000000000003', $$insert into public.cases (id, owner_user_id, patient_id, code, concern)
  values ('d5d5d5d5-2000-4000-8000-000000000003', 'd5d5d5d5-0000-4000-8000-000000000003', 'd5d5d5d5-1000-4000-8000-000000000003', 'F-C1', 'synthetic')$$), 'ok:1', 'a case for an owner with no profiles row is created');
select is((select (c.person_id is not null and pe.relation = 'self')::text from public.cases c join public.people pe on pe.id = c.person_id
            where c.id = 'd5d5d5d5-2000-4000-8000-000000000003'), 'true', 'and is bound to a new own profile');
select is((select count(*)::int from public.profiles where user_id = 'd5d5d5d5-0000-4000-8000-000000000003'), 1, 'the missing profiles row was made');

select * from finish();
rollback;
