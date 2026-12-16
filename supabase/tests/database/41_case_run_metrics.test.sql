-- Production monitoring (20261208000001): per-run numbers and fixed codes only; service role only; one row per run;
-- the daily view gives median / p95 time and the failure, timeout and banner rates. Synthetic ids only.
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
  ('dddddddd-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'd1@advisorai.test');
insert into public.patients (id, owner_user_id, age_years, sex) values
  ('dddddddd-1000-4000-8000-000000000001', 'dddddddd-0000-4000-8000-000000000001', 40, 'F');
insert into public.cases (id, owner_user_id, patient_id, code, concern) values
  ('dddddddd-2000-4000-8000-000000000001', 'dddddddd-0000-4000-8000-000000000001', 'dddddddd-1000-4000-8000-000000000001', 'AC-D1', 'synthetic');
insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, created_at) values
  ('dddddddd-3000-4000-8000-000000000001', 'dddddddd-0000-4000-8000-000000000001', 'dddddddd-2000-4000-8000-000000000001', 'case_analysis', '1', now() - interval '60 seconds'),
  ('dddddddd-3000-4000-8000-000000000002', 'dddddddd-0000-4000-8000-000000000001', 'dddddddd-2000-4000-8000-000000000001', 'case_analysis', '1', now() - interval '120 seconds'),
  ('dddddddd-3000-4000-8000-000000000003', 'dddddddd-0000-4000-8000-000000000001', 'dddddddd-2000-4000-8000-000000000001', 'case_analysis', '1', now() - interval '30 seconds');
insert into public.model_usage (owner_user_id, case_id, run_id, purpose, provider, model, tier, input_tokens, output_tokens, cost_micro_usd, latency_ms, attempts, outcome) values
  ('dddddddd-0000-4000-8000-000000000001', 'dddddddd-2000-4000-8000-000000000001', 'dddddddd-3000-4000-8000-000000000001', 'review.interim', 'fake', 'm', 2, 10, 5, 1000, 50, 1, 'success'),
  ('dddddddd-0000-4000-8000-000000000001', 'dddddddd-2000-4000-8000-000000000001', 'dddddddd-3000-4000-8000-000000000001', 'review.interim', 'fake', 'm', 2, 10, 5, 2500, 50, 1, 'success');

-- ── the backend records a run; the function adds total time, model calls and cost ───────────────
select is(tests.try_as(null, $$select public.record_case_run_metrics('dddddddd-3000-4000-8000-000000000001',
  '{"interim_review": 4200, "final_report": 900}'::jsonb, 'complete', false, null, true)$$, 'app_system'),
  'ok:1', 'app_system can record a finished run');
select is((select model_calls from public.case_run_metrics where run_id = 'dddddddd-3000-4000-8000-000000000001'), 2, 'model calls come from the usage ledger');
select is((select cost_micro_usd from public.case_run_metrics where run_id = 'dddddddd-3000-4000-8000-000000000001'), 3500::bigint, 'and so does the cost');
select ok((select total_ms from public.case_run_metrics where run_id = 'dddddddd-3000-4000-8000-000000000001') between 59000 and 90000, 'total time runs from the run start');
select is((select step_ms->>'interim_review' from public.case_run_metrics where run_id = 'dddddddd-3000-4000-8000-000000000001'), '4200', 'time per step is kept');
select is((select banner_shown from public.case_run_metrics where run_id = 'dddddddd-3000-4000-8000-000000000001'), true, 'the banner flag is kept');
select is(tests.try_as(null, $$select public.record_case_run_metrics('dddddddd-3000-4000-8000-000000000001', '{}'::jsonb, 'failed', true, 'x', false)$$, 'app_system'),
  'ok:1', 'recording the same run again is accepted');
select is((select outcome from public.case_run_metrics where run_id = 'dddddddd-3000-4000-8000-000000000001'), 'complete', 'but changes nothing: a run is recorded once');
select is((select count(*)::int from public.case_run_metrics), 1, 'one row per run');
select is(tests.try_as(null, $$select public.record_case_run_metrics('dddddddd-3000-4000-8000-0000000000ff', '{}'::jsonb, 'failed', false, null, false)$$, 'app_system'),
  'ok:1', 'an unknown run id records nothing');
select is((select count(*)::int from public.case_run_metrics), 1, 'and adds no row');

-- ── no patient content can be stored ────────────────────────────────────────────────────────────
select is(tests.try_as(null, $$select public.record_case_run_metrics('dddddddd-3000-4000-8000-000000000002', '[]'::jsonb, 'complete', false, null, false)$$, 'app_system'),
  'err:23514', 'step times must be an object');
select is(tests.try_as(null, $$select public.record_case_run_metrics('dddddddd-3000-4000-8000-000000000002', '{}'::jsonb, 'complete', false, 'Patient John has chest pain', false)$$, 'app_system'),
  'err:23514', 'a failure code is a fixed code, not free text');
select is(tests.try_as(null, $$select public.record_case_run_metrics('dddddddd-3000-4000-8000-000000000002', '{}'::jsonb, 'weird', false, null, false)$$, 'app_system'),
  'err:23514', 'the outcome is one of three words');
select is((select count(*)::int from information_schema.columns where table_schema = 'public' and table_name = 'case_run_metrics' and column_name in ('owner_user_id', 'case_id', 'patient_id', 'text', 'concern')), 0, 'no person, case or text column exists');

-- ── service role only ───────────────────────────────────────────────────────────────────────────
select is((select relrowsecurity from pg_class where oid = 'public.case_run_metrics'::regclass), true, 'row level security is on');
select is(tests.try_as('dddddddd-0000-4000-8000-000000000001', $$select 1 from public.case_run_metrics$$, 'authenticated'), 'err:42501', 'a signed-in person cannot read it');
select is(tests.try_as(null, $$select 1 from public.case_run_metrics$$, 'anon'), 'err:42501', 'anon cannot read it');
select is(tests.try_as('dddddddd-0000-4000-8000-000000000001', $$insert into public.case_run_metrics (run_id, total_ms, outcome) values (gen_random_uuid(), 1, 'complete')$$, 'authenticated'), 'err:42501', 'nor write it');
select is(tests.try_as('dddddddd-0000-4000-8000-000000000001', $$select 1 from public.case_run_metrics_daily$$, 'authenticated'), 'err:42501', 'nor read the daily view');
select is(tests.try_as('dddddddd-0000-4000-8000-000000000001', $$select public.record_case_run_metrics('dddddddd-3000-4000-8000-000000000002', '{}'::jsonb, 'complete', false, null, false)$$, 'authenticated'), 'err:42501', 'nor call the recorder');
select is(tests.try_as(null, $$select 1 from public.case_run_metrics$$, 'service_role'), 'ok:1', 'the service role can read it');
select is(tests.try_as(null, $$delete from public.case_run_metrics$$, 'service_role'), 'err:42501', 'and cannot delete from it');

-- ── the daily view: median, p95, failure, timeout and banner rates ──────────────────────────────
reset role;
insert into public.case_run_metrics (run_id, total_ms, outcome, timed_out, banner_shown, created_at) values
  (gen_random_uuid(), 10000, 'complete', false, false, '2026-01-05 10:00+00'),
  (gen_random_uuid(), 20000, 'complete', false, true,  '2026-01-05 11:00+00'),
  (gen_random_uuid(), 30000, 'partial',  false, false, '2026-01-05 12:00+00'),
  (gen_random_uuid(), 100000, 'failed',  true,  false, '2026-01-05 13:00+00');
select is((select runs from public.case_run_metrics_daily where day = '2026-01-05'), 4::bigint, 'the view counts runs per day');
select is((select median_ms from public.case_run_metrics_daily where day = '2026-01-05'), 25000, 'median time');
select is((select p95_ms from public.case_run_metrics_daily where day = '2026-01-05'), 89500, 'p95 time');
select is((select failure_rate from public.case_run_metrics_daily where day = '2026-01-05'), 0.25, 'failure rate');
select is((select timeout_rate from public.case_run_metrics_daily where day = '2026-01-05'), 0.25, 'timeout rate');
select is((select banner_rate from public.case_run_metrics_daily where day = '2026-01-05'), 0.25, 'banner rate');

select * from finish();
rollback;
