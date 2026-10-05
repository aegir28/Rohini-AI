-- Phase 5: question states (owner-only, forced RLS) and the second-opinion columns (documents.role, baseline run).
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
  ('eeeeeeee-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'e1@advisorai.test'),
  ('eeeeeeee-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'e2@advisorai.test');
insert into public.patients (id, owner_user_id, age_years, sex) values
  ('eeeeeeee-1000-4000-8000-000000000001', 'eeeeeeee-0000-4000-8000-000000000001', 52, 'M'),
  ('eeeeeeee-1000-4000-8000-000000000002', 'eeeeeeee-0000-4000-8000-000000000002', 41, 'F');
insert into public.cases (id, owner_user_id, patient_id, code, concern) values
  ('eeeeeeee-2000-4000-8000-000000000001', 'eeeeeeee-0000-4000-8000-000000000001', 'eeeeeeee-1000-4000-8000-000000000001', 'AC-E1', 'synthetic one'),
  ('eeeeeeee-2000-4000-8000-000000000002', 'eeeeeeee-0000-4000-8000-000000000002', 'eeeeeeee-1000-4000-8000-000000000002', 'AC-E2', 'synthetic two');
insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, orchestrator, status, idempotency_key) values
  ('eeeeeeee-3000-4000-8000-000000000001', 'eeeeeeee-0000-4000-8000-000000000001', 'eeeeeeee-2000-4000-8000-000000000001', 'case_analysis', '1', 'n8n', 'complete', 'key-e1-aaaaaaaa'),
  ('eeeeeeee-3000-4000-8000-000000000002', 'eeeeeeee-0000-4000-8000-000000000002', 'eeeeeeee-2000-4000-8000-000000000002', 'case_analysis', '1', 'n8n', 'complete', 'key-e2-aaaaaaaa');

-- ── question_states: owner-only ─────────────────────────────────────────────────────────────────
select is((select relrowsecurity and relforcerowsecurity from pg_class where oid = 'public.question_states'::regclass), true, 'RLS is enabled and forced on question_states');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$insert into public.question_states (case_id, run_id, question_id, status, note)
  values ('eeeeeeee-2000-4000-8000-000000000001', 'eeeeeeee-3000-4000-8000-000000000001', 'q_1', 'partially_answered', 'asked on Monday')$$),
  'ok:1', 'an owner can save the state of a question of their own run');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$insert into public.question_states (case_id, run_id, question_id)
  values ('eeeeeeee-2000-4000-8000-000000000001', 'eeeeeeee-3000-4000-8000-000000000001', 'q_1')$$),
  'err:23505', 'one row per (run, question)');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$insert into public.question_states (case_id, run_id, question_id)
  values ('eeeeeeee-2000-4000-8000-000000000002', 'eeeeeeee-3000-4000-8000-000000000002', 'q_9')$$),
  'err:23503', 'an owner cannot write a state for someone else''s run (the owner defaults to the caller, so the composite key refuses it)');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$insert into public.question_states (owner_user_id, case_id, run_id, question_id)
  values ('eeeeeeee-0000-4000-8000-000000000002', 'eeeeeeee-2000-4000-8000-000000000002', 'eeeeeeee-3000-4000-8000-000000000002', 'q_9')$$),
  'err:42501', 'nor by naming another owner');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$select id from public.question_states$$), 'ok:1', 'the owner reads their own state');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000002', $$select id from public.question_states$$), 'ok:0', 'another user reads none of it');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000002', $$update public.question_states set status = 'answered'$$), 'ok:0', 'another user cannot update it');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$update public.question_states set status = 'answered', note = 'done' where question_id = 'q_1'$$), 'ok:1', 'the owner can edit status and note');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$update public.question_states set question_id = 'q_2'$$), 'err:42501', 'the question id cannot be changed (no grant)');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$update public.question_states set owner_user_id = 'eeeeeeee-0000-4000-8000-000000000002'$$), 'err:42501', 'nor the owner');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$update public.question_states set status = 'solved'$$), 'err:23514', 'status is a fixed list');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$update public.question_states set note = repeat('x', 2001)$$), 'err:23514', 'a note is bounded');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$delete from public.question_states$$), 'err:42501', 'a user cannot delete rows directly');
select is(tests.try_as(null, $$select 1 from public.question_states$$, 'anon'), 'err:42501', 'anon has no access');
select is(tests.try_as(null, $$select 1 from public.question_states$$, 'app_system'), 'err:42501', 'the system path cannot read a person''s notes');
select is(tests.try_as(null, $$insert into public.question_states (owner_user_id, case_id, run_id, question_id)
  values ('eeeeeeee-0000-4000-8000-000000000001', 'eeeeeeee-2000-4000-8000-000000000001', 'eeeeeeee-3000-4000-8000-000000000001', 'q_5')$$, 'app_system'),
  'err:42501', 'nor write one');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$insert into public.question_states (case_id, run_id, question_id)
  values ('eeeeeeee-2000-4000-8000-000000000001', 'eeeeeeee-3000-4000-8000-000000000001', 'bad id')$$),
  'err:23514', 'a question id has a safe pattern');

-- ── AI artifacts stay append-only and immutable for users ──────────────────────────────────────
insert into public.analysis_artifacts (owner_user_id, case_id, run_id, kind, key, schema_version, status, payload) values
  ('eeeeeeee-0000-4000-8000-000000000001', 'eeeeeeee-2000-4000-8000-000000000001', 'eeeeeeee-3000-4000-8000-000000000001', 'questions', '-', 'questions.v1', 'ok', '{"questions": []}');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$update public.analysis_artifacts set payload = '{}'$$), 'err:42501', 'a user cannot rewrite an AI artifact');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000002', $$select id from public.analysis_artifacts$$), 'ok:0', 'nor read someone else''s');

-- ── documents.role ─────────────────────────────────────────────────────────────────────────────
insert into public.documents (id, owner_user_id, case_id, type, title, status, storage_path, mime_type, size_bytes, pages, role) values
  ('eeeeeeee-4000-4000-8000-000000000001', 'eeeeeeee-0000-4000-8000-000000000001', 'eeeeeeee-2000-4000-8000-000000000001', 'lab', 'a record', 'ready',
   'eeeeeeee-0000-4000-8000-000000000001/eeeeeeee-2000-4000-8000-000000000001/eeeeeeee-4000-4000-8000-000000000001', 'application/pdf', 1000, 1, 'record'),
  ('eeeeeeee-4000-4000-8000-000000000002', 'eeeeeeee-0000-4000-8000-000000000001', 'eeeeeeee-2000-4000-8000-000000000001', 'consult', 'second doctor', 'ready',
   'eeeeeeee-0000-4000-8000-000000000001/eeeeeeee-2000-4000-8000-000000000001/eeeeeeee-4000-4000-8000-000000000002', 'application/pdf', 1000, 1, 'second_opinion');
select is((select role from public.documents where id = 'eeeeeeee-4000-4000-8000-000000000001'), 'record', 'a document is a record');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$update public.documents set role = 'record' where id = 'eeeeeeee-4000-4000-8000-000000000002'$$), 'err:42501', 'a document''s role cannot be changed');
select is(tests.try_as('eeeeeeee-0000-4000-8000-000000000001', $$insert into public.documents (case_id, type, title, storage_path, role)
  values ('eeeeeeee-2000-4000-8000-000000000001', 'lab', 'x', 'nope', 'owner')$$), 'err:23514', 'role is a fixed list');

-- ── a second-opinion run: baseline artifacts readable by the system ONLY while it is active ─────────
insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, orchestrator, status, idempotency_key, baseline_run_id) values
  ('eeeeeeee-3000-4000-8000-000000000003', 'eeeeeeee-0000-4000-8000-000000000001', 'eeeeeeee-2000-4000-8000-000000000001', 'second_opinion', '1', 'n8n', 'running', 'key-e1-bbbbbbbb', 'eeeeeeee-3000-4000-8000-000000000001');
select is(tests.try_as(null, $$select id from public.analysis_artifacts where run_id = 'eeeeeeee-3000-4000-8000-000000000001'$$, 'app_system'), 'ok:1',
  'while the second-opinion run is active the system reads its baseline''s artifacts');
select is(tests.try_as(null, $$select id from public.analysis_artifacts where run_id = 'eeeeeeee-3000-4000-8000-000000000002'$$, 'app_system'), 'ok:0',
  'but not any other finished run''s');
select is(tests.try_as(null, $$select role from public.documents$$, 'app_system'), 'ok:2', 'the system can read the document role (an active run exists for the case)');
select is(tests.try_as(null, $$select title from public.documents$$, 'app_system'), 'err:42501', 'and still not the title');
update public.workflow_runs set status = 'complete', finished_at = now() where id = 'eeeeeeee-3000-4000-8000-000000000003';
select is(tests.try_as(null, $$select id from public.analysis_artifacts where run_id = 'eeeeeeee-3000-4000-8000-000000000001'$$, 'app_system'), 'ok:0',
  'once the second-opinion run has ended the baseline is closed again');
select throws_ok($$insert into public.workflow_runs (owner_user_id, case_id, definition, definition_version, orchestrator, baseline_run_id)
  values ('eeeeeeee-0000-4000-8000-000000000001', 'eeeeeeee-2000-4000-8000-000000000001', 'second_opinion', '1', 'n8n', 'eeeeeeee-3000-4000-8000-000000000002')$$,
  '23503', null, 'a baseline must be a run of the same case and owner');

select * from finish();
rollback;
