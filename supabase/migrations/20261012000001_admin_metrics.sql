-- Operational metrics and a daily spend read, as two SECURITY DEFINER functions that return COUNTERS ONLY.
--
--   public.ai_spend_since(p_since)   total priced cost since a time (the daily budget guard).
--   public.admin_metrics(p_since)    run, model-call, latency, retry, error, cost and verification aggregates.
--
-- Neither returns a row of a person's data: no owner, case or run id, no text, no payload. The usage ledger and run
-- tables stay as narrow as before (`app_system` keeps its column-limited reads); these functions are the only way the
-- backend reads cross-user aggregates, and only `app_system` may execute them (the backend then allows named admins only).
create function public.ai_spend_since(p_since timestamptz) returns bigint
language sql stable security definer set search_path = '' as $$
  select coalesce(sum(m.cost_micro_usd), 0)::bigint from public.model_usage m where m.created_at >= p_since;
$$;

create function public.admin_metrics(p_since timestamptz) returns jsonb
language sql stable security definer set search_path = '' as $$
with
  runs as (
    select r.status, extract(epoch from (r.finished_at - r.started_at)) as secs
    from public.workflow_runs r where r.created_at >= p_since
  ),
  usage as (select * from public.model_usage m where m.created_at >= p_since),
  ver as (
    select a.payload -> 'counts' as counts
    from public.analysis_artifacts a where a.kind = 'verification' and a.created_at >= p_since
  ),
  daily as (
    select date_trunc('day', m.created_at) as day, count(*) as calls, coalesce(sum(m.cost_micro_usd), 0) as cost
    from usage m group by 1 order by 1
  ),
  models as (
    select m.provider, m.model, count(*) as calls, coalesce(sum(m.cost_micro_usd), 0) as cost
    from usage m group by 1, 2 order by 1, 2
  )
select jsonb_build_object(
  'since', p_since,
  'runs', jsonb_build_object(
    'total', (select count(*) from runs),
    'complete', (select count(*) from runs where status = 'complete'),
    'partial', (select count(*) from runs where status = 'partial'),
    'failed', (select count(*) from runs where status = 'failed'),
    'cancelled', (select count(*) from runs where status = 'cancelled'),
    'in_progress', (select count(*) from runs where status in ('queued', 'running')),
    'avg_duration_seconds', (select round(avg(secs)::numeric, 2) from runs where secs is not null)
  ),
  'model_calls', jsonb_build_object(
    'calls', (select count(*) from usage),
    'input_tokens', (select coalesce(sum(input_tokens), 0) from usage),
    'output_tokens', (select coalesce(sum(output_tokens), 0) from usage),
    'cost_micro_usd', (select coalesce(sum(cost_micro_usd), 0) from usage),
    'unpriced_calls', (select count(*) from usage where cost_micro_usd is null),
    'cases_with_calls', (select count(distinct case_id) from usage),
    'avg_latency_ms', (select round(avg(latency_ms)::numeric, 1) from usage),
    'p50_latency_ms', (select percentile_cont(0.5) within group (order by latency_ms) from usage),
    'p95_latency_ms', (select percentile_cont(0.95) within group (order by latency_ms) from usage),
    'retries', (select coalesce(sum(attempts - 1), 0) from usage),
    'provider_errors', (select count(*) from usage where outcome <> 'success'),
    'by_model', (select coalesce(jsonb_agg(jsonb_build_object(
      'provider', provider, 'model', model, 'calls', calls, 'cost_micro_usd', cost)), '[]'::jsonb) from models),
    'daily', (select coalesce(jsonb_agg(jsonb_build_object(
      'day', to_char(day, 'YYYY-MM-DD'), 'calls', calls, 'cost_micro_usd', cost)), '[]'::jsonb) from daily)
  ),
  'verification', jsonb_build_object(
    'runs', (select count(*) from ver),
    'claims_supported', (select coalesce(sum(coalesce((counts ->> 'supported')::int, 0)), 0) from ver),
    'claims_partially_supported',
      (select coalesce(sum(coalesce((counts ->> 'partially_supported')::int, 0)), 0) from ver),
    'claims_unclear', (select coalesce(sum(coalesce((counts ->> 'unclear')::int, 0)), 0) from ver),
    'claims_contradicted', (select coalesce(sum(coalesce((counts ->> 'contradicted')::int, 0)), 0) from ver),
    'claims_insufficient', (select coalesce(sum(coalesce((counts ->> 'insufficient')::int, 0)), 0) from ver),
    'stage_failures', (
      select count(*) from public.workflow_steps s join public.workflow_runs r on r.id = s.run_id
      where r.created_at >= p_since and s.node = 'evidence_verification' and s.status = 'failed')
  )
);
$$;

revoke all on function public.ai_spend_since(timestamptz) from public, anon, authenticated, service_role;
revoke all on function public.admin_metrics(timestamptz) from public, anon, authenticated, service_role;
grant execute on function public.ai_spend_since(timestamptz) to app_system;
grant execute on function public.admin_metrics(timestamptz) to app_system;

do $$
begin
  if has_function_privilege('anon', 'public.admin_metrics(timestamptz)', 'execute')
     or has_function_privilege('authenticated', 'public.admin_metrics(timestamptz)', 'execute')
     or has_function_privilege('app_backend', 'public.admin_metrics(timestamptz)', 'execute')
     or has_function_privilege('service_role', 'public.admin_metrics(timestamptz)', 'execute')
     or has_function_privilege('anon', 'public.ai_spend_since(timestamptz)', 'execute')
     or has_function_privilege('authenticated', 'public.ai_spend_since(timestamptz)', 'execute')
     or has_function_privilege('app_backend', 'public.ai_spend_since(timestamptz)', 'execute') then
    raise exception 'only app_system may read the aggregate metrics';
  end if;
  if not has_function_privilege('app_system', 'public.admin_metrics(timestamptz)', 'execute')
     or not has_function_privilege('app_system', 'public.ai_spend_since(timestamptz)', 'execute') then
    raise exception 'app_system must be able to read the aggregate metrics';
  end if;
end $$;
