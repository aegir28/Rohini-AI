-- Production monitoring: one row per finished analysis (run) with its timing, model calls, cost, outcome and whether the
-- emergency banner was shown. NO patient content and no person or case id: only the run's own id (not linked by a foreign
-- key, so deleting a case or an account never has to touch it) and numbers and fixed codes.
-- Access: service role only (RLS on, no policy for anyone else, table privileges revoked from the other roles).
-- Not applied to the live project by this change. Rollback: supabase/rollback/20261208000001_case_run_metrics.down.sql
create table public.case_run_metrics (
  run_id          uuid primary key,
  created_at      timestamptz not null default now(),
  total_ms        integer not null check (total_ms >= 0),
  step_ms         jsonb not null default '{}'::jsonb check (jsonb_typeof(step_ms) = 'object'),
  model_calls     integer not null default 0 check (model_calls >= 0),
  cost_micro_usd  bigint not null default 0 check (cost_micro_usd >= 0),
  outcome         text not null check (outcome in ('complete', 'partial', 'failed')),
  timed_out       boolean not null default false,
  failure_code    text check (failure_code is null or failure_code ~ '^[a-z][a-z0-9_.:-]{0,63}$'),
  banner_shown    boolean not null default false
);
create index case_run_metrics_created_idx on public.case_run_metrics (created_at);

alter table public.case_run_metrics enable row level security;
alter table public.case_run_metrics force row level security;
revoke all on public.case_run_metrics from public, anon, authenticated;
grant select, insert on public.case_run_metrics to service_role;
create policy case_run_metrics_service_only on public.case_run_metrics for all to service_role using (true) with check (true);

-- The backend records a finished run through this function: it adds the total time (run start to now), the model calls and
-- the cost from the usage ledger, so the backend sends only the step times, the outcome and the banner flag.
create function public.record_case_run_metrics(
  p_run_id uuid, p_step_ms jsonb, p_outcome text, p_timed_out boolean, p_failure_code text, p_banner boolean
) returns void
language sql security definer set search_path = public, pg_temp as $$
  insert into public.case_run_metrics
    (run_id, total_ms, step_ms, model_calls, cost_micro_usd, outcome, timed_out, failure_code, banner_shown)
  select p_run_id,
         greatest(0, (extract(epoch from (now() - r.created_at)) * 1000)::integer),
         coalesce(p_step_ms, '{}'::jsonb),
         coalesce((select count(*) from public.model_usage u where u.run_id = r.id), 0),
         coalesce((select sum(u.cost_micro_usd) from public.model_usage u where u.run_id = r.id), 0),
         p_outcome, coalesce(p_timed_out, false), p_failure_code, coalesce(p_banner, false)
  from public.workflow_runs r where r.id = p_run_id
  on conflict (run_id) do nothing;  -- a run is recorded once, however many times it is finished
$$;
revoke all on function public.record_case_run_metrics(uuid, jsonb, text, boolean, text, boolean)
  from public, anon, authenticated, service_role;
grant execute on function public.record_case_run_metrics(uuid, jsonb, text, boolean, text, boolean) to app_system;

-- Per day (UTC): how long runs take (median, p95), how often they fail or time out, how often the banner is shown.
create view public.case_run_metrics_daily with (security_invoker = true) as
select (created_at at time zone 'UTC')::date                                        as day,
       count(*)                                                                     as runs,
       (percentile_cont(0.5) within group (order by total_ms))::integer             as median_ms,
       (percentile_cont(0.95) within group (order by total_ms))::integer            as p95_ms,
       round(avg((outcome = 'failed')::int)::numeric, 4)                            as failure_rate,
       round(avg(timed_out::int)::numeric, 4)                                       as timeout_rate,
       round(avg(banner_shown::int)::numeric, 4)                                    as banner_rate,
       round(avg(model_calls)::numeric, 1)                                          as avg_model_calls,
       sum(cost_micro_usd)                                                          as cost_micro_usd
from public.case_run_metrics
group by 1;
revoke all on public.case_run_metrics_daily from public, anon, authenticated;
grant select on public.case_run_metrics_daily to service_role;
