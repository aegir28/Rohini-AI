-- Run health for administrators and alerting: failed-run rate, p95 latency and cost per run over a window.
-- Read-only and additive: one SECURITY DEFINER function over workflow_runs and model_usage, executable only by
-- app_system. Numbers only. Rollback: supabase/rollback/20261101000002_admin_run_health.down.sql.

create function public.admin_run_health(p_days integer default 7) returns jsonb
language sql stable security definer set search_path = '' as $$
with win as (select now() - make_interval(days => least(greatest(p_days, 1), 90)) as since),
runs as (
  select r.id, r.status, greatest(extract(epoch from (r.finished_at - r.created_at)), 0) as seconds
    from public.workflow_runs r, win
   where r.created_at >= win.since and r.status in ('complete', 'partial', 'failed')
),
cost as (
  select m.run_id, sum(m.cost_micro_usd) as micro
    from public.model_usage m join runs on runs.id = m.run_id group by m.run_id
)
select jsonb_build_object(
  'window_days', least(greatest(p_days, 1), 90),
  'runs', (select count(*) from runs),
  'failed', (select count(*) from runs where status = 'failed'),
  'partial', (select count(*) from runs where status = 'partial'),
  'failed_rate', (select case when count(*) = 0 then null else round(count(*) filter (where status = 'failed')::numeric / count(*), 4) end from runs),
  'p50_seconds', (select round((percentile_cont(0.5) within group (order by seconds))::numeric, 2) from runs),
  'p95_seconds', (select round((percentile_cont(0.95) within group (order by seconds))::numeric, 2) from runs),
  'avg_cost_micro_usd', (select round(avg(micro)) from cost),
  'p95_cost_micro_usd', (select round((percentile_cont(0.95) within group (order by micro))::numeric) from cost),
  'active', (select count(*) from public.workflow_runs where status in ('queued', 'running'))
)
$$;

revoke all on function public.admin_run_health(integer) from public, anon, authenticated, service_role;
grant execute on function public.admin_run_health(integer) to app_system;
