-- Aggregate metrics: only app_system can execute them, and they return counters only (no person's data).
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

create schema tests;
create function tests.try_as(as_role text, stmt text) returns text
language plpgsql as $$
declare n bigint;
begin
  perform set_config('role', as_role, true);
  execute stmt;
  get diagnostics n = row_count;
  execute 'reset role';
  return 'ok:' || n;
exception when others then
  execute 'reset role';
  return 'err:' || sqlstate;
end $$;
do $$ begin execute format('grant app_system, app_backend to %I', current_user); end $$;

-- ── Who may execute ────────────────────────────────────────────────
select is(tests.try_as('app_system', $$select public.admin_metrics(now() - interval '1 day')$$), 'ok:1', 'app_system can read metrics');
select is(tests.try_as('app_backend', $$select public.admin_metrics(now() - interval '1 day')$$), 'err:42501', 'app_backend cannot');
select is(tests.try_as('authenticated', $$select public.admin_metrics(now() - interval '1 day')$$), 'err:42501', 'authenticated cannot');
select is(tests.try_as('anon', $$select public.admin_metrics(now() - interval '1 day')$$), 'err:42501', 'anon cannot');
select is(tests.try_as('app_system', $$select public.ai_spend_since(now() - interval '1 day')$$), 'ok:1', 'app_system can read the daily spend');
select is(tests.try_as('app_backend', $$select public.ai_spend_since(now() - interval '1 day')$$), 'err:42501', 'app_backend cannot read the daily spend');
select is(tests.try_as('authenticated', $$select public.ai_spend_since(now() - interval '1 day')$$), 'err:42501', 'authenticated cannot read the daily spend');
select ok((select prosecdef and proconfig @> array['search_path=""'] from pg_proc where oid = 'public.admin_metrics(timestamptz)'::regprocedure), 'admin_metrics is SECURITY DEFINER with an empty search_path');
select ok((select prosecdef and proconfig @> array['search_path=""'] from pg_proc where oid = 'public.ai_spend_since(timestamptz)'::regprocedure), 'ai_spend_since is SECURITY DEFINER with an empty search_path');

-- ── The shape: counters only ───────────────────────────────────────
select ok((select (public.admin_metrics(now() - interval '1 day')) ?& array['since', 'runs', 'model_calls', 'verification']), 'the four top-level sections');
select ok((select jsonb_typeof(public.admin_metrics(now() - interval '1 day') -> 'model_calls' -> 'by_model') = 'array'), 'by_model is an array');

-- ── Behaviour on known rows (measured as a change, so rows already in the database do not matter) ──
create temp table before_m as select public.admin_metrics(now() - interval '1 hour') as j,
                                     public.ai_spend_since(now() - interval '1 hour') as spend;
insert into auth.users (id, aud, role, email) values
  ('99999999-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'm1@advisorai.test');
insert into public.patients (id, owner_user_id, age_years, sex) values
  ('99999999-1000-4000-8000-000000000001', '99999999-0000-4000-8000-000000000001', 40, 'F');
insert into public.cases (id, owner_user_id, patient_id, code, concern) values
  ('99999999-2000-4000-8000-000000000001', '99999999-0000-4000-8000-000000000001',
   '99999999-1000-4000-8000-000000000001', 'AC-M00001', 'x');
insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, status, idempotency_key,
                                  started_at, finished_at)
  values ('99999999-3000-4000-8000-000000000001', '99999999-0000-4000-8000-000000000001',
          '99999999-2000-4000-8000-000000000001', 'case_analysis', 1, 'complete', 'metrics-key-0001',
          now() - interval '10 seconds', now());
insert into public.model_usage (owner_user_id, case_id, run_id, node, purpose, provider, model, tier, input_tokens,
                                output_tokens, cost_micro_usd, latency_ms, attempts, outcome)
  values ('99999999-0000-4000-8000-000000000001', '99999999-2000-4000-8000-000000000001',
          '99999999-3000-4000-8000-000000000001', 'agent.general_medicine', 'specialist', 'fake', 'fake-medium', 2,
          100, 50, 10, 100, 1, 'success'),
         ('99999999-0000-4000-8000-000000000001', '99999999-2000-4000-8000-000000000001',
          '99999999-3000-4000-8000-000000000001', 'interim_review', 'review', 'fake', 'fake-medium', 2,
          200, 80, 30, 300, 3, 'schema_invalid');
create temp table after_m as select public.admin_metrics(now() - interval '1 hour') as j,
                                    public.ai_spend_since(now() - interval '1 hour') as spend;
create function tests.delta(section text, field text) returns numeric language sql as $$
  select (a.j -> section ->> field)::numeric - (b.j -> section ->> field)::numeric from after_m a, before_m b
$$;
select is(tests.delta('runs', 'complete'), 1::numeric, 'one more complete run');
select is(tests.delta('runs', 'total'), 1::numeric, 'one more run');
select is(tests.delta('model_calls', 'calls'), 2::numeric, 'two more model calls');
select is(tests.delta('model_calls', 'input_tokens'), 300::numeric, 'input tokens summed');
select is(tests.delta('model_calls', 'output_tokens'), 130::numeric, 'output tokens summed');
select is(tests.delta('model_calls', 'cost_micro_usd'), 40::numeric, 'cost summed');
select is(tests.delta('model_calls', 'retries'), 2::numeric, 'retries are attempts beyond the first');
select is(tests.delta('model_calls', 'provider_errors'), 1::numeric, 'one more provider error (non-success outcome)');
select is(tests.delta('model_calls', 'cases_with_calls'), 1::numeric, 'one more case with calls');
select ok((select (j -> 'model_calls' ->> 'p95_latency_ms')::numeric >= (j -> 'model_calls' ->> 'p50_latency_ms')::numeric from after_m), 'p95 latency is not below p50');
select is((select a.spend - b.spend from after_m a, before_m b), 40::bigint, 'the daily spend reader sums the cost');
select is(public.ai_spend_since(now() + interval '1 hour'), 0::bigint, 'nothing counts before the cutoff');
-- Nothing identifying anywhere in the output.
select ok((select position('99999999-' in j::text) = 0 from after_m), 'no owner, case or run id in the metrics');

select * from finish();
rollback;
