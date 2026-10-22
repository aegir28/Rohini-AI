-- Cost per run and per stage for administrators. Read-only and additive: two SECURITY DEFINER functions over
-- public.model_usage (which stays unreadable to every other role), executable only by app_system, like the other
-- admin_* readers. Numbers only: no content, no case or user ids. Rollback: supabase/rollback/20261101000001_admin_run_costs.down.sql.

create function public.admin_run_costs(p_limit integer default 50) returns jsonb
language sql stable security definer set search_path = '' as $$
select coalesce(jsonb_agg(t.x order by t.last_call desc), '[]'::jsonb)
from (
  select max(m.created_at) as last_call,
         jsonb_build_object(
           'run_id', m.run_id,
           'calls', count(*),
           'input_tokens', coalesce(sum(m.input_tokens), 0),
           'output_tokens', coalesce(sum(m.output_tokens), 0),
           'cost_micro_usd', coalesce(sum(m.cost_micro_usd), 0),
           'latency_ms', coalesce(sum(m.latency_ms), 0),
           'last_call', max(m.created_at)
         ) as x
    from public.model_usage m
   where m.run_id is not null
   group by m.run_id
   order by max(m.created_at) desc
   limit least(greatest(p_limit, 1), 200)
) t
$$;

create function public.admin_run_cost_by_stage(p_run uuid) returns jsonb
language sql stable security definer set search_path = '' as $$
select coalesce(jsonb_agg(t.x order by t.cost desc), '[]'::jsonb)
from (
  select coalesce(sum(m.cost_micro_usd), 0) as cost,
         jsonb_build_object(
           'stage', coalesce(m.node, 'unassigned'),
           'calls', count(*),
           'input_tokens', coalesce(sum(m.input_tokens), 0),
           'output_tokens', coalesce(sum(m.output_tokens), 0),
           'cost_micro_usd', coalesce(sum(m.cost_micro_usd), 0),
           'latency_ms', coalesce(sum(m.latency_ms), 0)
         ) as x
    from public.model_usage m
   where m.run_id = p_run
   group by m.node
) t
$$;

revoke all on function public.admin_run_costs(integer), public.admin_run_cost_by_stage(uuid)
  from public, anon, authenticated, service_role;
grant execute on function public.admin_run_costs(integer), public.admin_run_cost_by_stage(uuid) to app_system;
