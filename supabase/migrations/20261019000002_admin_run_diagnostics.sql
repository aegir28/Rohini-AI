-- Admin-only diagnostics of ONE run: fixed codes and counters, never text, never a person's data (additive).
-- Steps with their status and error code, every specialist with its status and reason code, and the model
-- calls of the run (count, retries, errors, cost). Only app_system may execute it; the backend then allows named
-- administrators only. Rollback: supabase/rollback/20261019000002_admin_run_diagnostics.down.sql
create function public.admin_run_diagnostics(p_run uuid) returns jsonb
language sql stable security definer set search_path = '' as $$
select jsonb_build_object(
  'run', (select jsonb_build_object('status', r.status, 'definition', r.definition,
            'seconds', extract(epoch from (coalesce(r.finished_at, now()) - r.started_at))::int)
          from public.workflow_runs r where r.id = p_run),
  'steps', coalesce((select jsonb_agg(jsonb_build_object('node', s.node, 'status', s.status,
            'attempts', s.attempts, 'error_code', s.error_code) order by s.n)
          from public.workflow_steps s where s.run_id = p_run), '[]'::jsonb),
  'specialists', coalesce((select jsonb_agg(jsonb_build_object('agent', a.key, 'status', a.status,
            'reason_code', a.reason_code) order by a.key)
          from public.analysis_artifacts a where a.run_id = p_run and a.kind = 'specialist'), '[]'::jsonb),
  'model_calls', (select jsonb_build_object('calls', count(*), 'retries', coalesce(sum(m.attempts - 1), 0),
            'errors', count(*) filter (where m.outcome <> 'ok' and m.outcome <> 'success'),
            'cost_micro_usd', coalesce(sum(m.cost_micro_usd), 0))
          from public.model_usage m where m.run_id = p_run)
);
$$;
revoke all on function public.admin_run_diagnostics(uuid) from public, anon, authenticated, service_role;
grant execute on function public.admin_run_diagnostics(uuid) to app_system;
