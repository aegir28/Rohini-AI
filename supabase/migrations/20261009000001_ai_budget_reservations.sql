-- Cross-process budget reservation (ADR 0012, hardening).
--
-- The cumulative model budget (INR 5,000) must hold across EVERY backend worker/process. A reservation kept in one
-- process's memory cannot: two workers can each see "enough budget left" and both spend it. The reservation is
-- therefore made in ONE atomic database step:
--
--   public.ai_budget_reserve(estimate, usable_budget, ttl)
--     takes a transaction-scoped advisory lock (all reservers queue, in every process), drops expired reservations,
--     reads recorded spend (model_usage) + reservations still in flight, and inserts the new reservation only if
--     spent + in_flight + estimate <= usable_budget. It returns the reservation id, or NULL when refused.
--   public.ai_budget_release(token)   frees a reservation once the call finished (its real cost is in the ledger).
--
-- A reservation EXPIRES (ttl) so a worker that died mid-call cannot lock budget forever; the backend refuses a ttl
-- shorter than the worst-case call (config check). The table is reachable only through these two SECURITY DEFINER
-- functions: app_system gets EXECUTE on them and no table privilege at all, so it cannot read, edit or fabricate
-- reservations or read the ledger through this path. Nothing here stores a prompt, an answer, a name or a case id.
create table public.ai_budget_reservations (
  id         uuid primary key default gen_random_uuid(),
  micro_usd  bigint not null check (micro_usd > 0),
  created_at timestamptz not null default now(),
  expires_at timestamptz not null,
  constraint ai_budget_reservations_expiry_after_creation check (expires_at > created_at)
);
create index ai_budget_reservations_expiry_idx on public.ai_budget_reservations (expires_at);

alter table public.ai_budget_reservations enable row level security;
alter table public.ai_budget_reservations force row level security;
revoke all on public.ai_budget_reservations from public, anon, authenticated, service_role, app_system;
-- The functions below run as the table owner. The policy makes that explicit even where the owner has no
-- BYPASSRLS; no client role has any policy, so no client can see a row.
create policy ai_budget_reservations_owner_only on public.ai_budget_reservations
  for all to postgres using (true) with check (true);

create function public.ai_budget_reserve(p_micro_usd bigint, p_usable_micro_usd bigint, p_ttl_seconds integer)
returns table (token uuid, spent_micro_usd bigint, in_flight_micro_usd bigint)
language plpgsql security definer set search_path = '' as $$
declare
  v_spent  bigint;
  v_flight bigint;
  v_id     uuid;
begin
  if p_micro_usd is null or p_micro_usd <= 0 or p_usable_micro_usd is null or p_usable_micro_usd <= 0
     or p_ttl_seconds is null or p_ttl_seconds not between 60 and 86400 then
    raise exception 'invalid budget reservation request' using errcode = '22023';
  end if;
  -- One global queue for every backend process: the check and the insert below are indivisible.
  perform pg_advisory_xact_lock(hashtextextended('advisorai.ai_budget', 0));
  delete from public.ai_budget_reservations where expires_at <= now();
  select coalesce(sum(m.cost_micro_usd), 0)::bigint into v_spent from public.model_usage m;
  select coalesce(sum(r.micro_usd), 0)::bigint into v_flight from public.ai_budget_reservations r;
  if v_spent + v_flight + p_micro_usd > p_usable_micro_usd then
    return query select null::uuid, v_spent, v_flight;
    return;
  end if;
  insert into public.ai_budget_reservations (micro_usd, expires_at)
    values (p_micro_usd, now() + make_interval(secs => p_ttl_seconds))
    returning id into v_id;
  return query select v_id, v_spent, v_flight + p_micro_usd;
end $$;

create function public.ai_budget_release(p_token uuid) returns void
language sql security definer set search_path = '' as $$
  delete from public.ai_budget_reservations where id = p_token;
$$;

revoke all on function public.ai_budget_reserve(bigint, bigint, integer) from public, anon, authenticated, service_role;
revoke all on function public.ai_budget_release(uuid) from public, anon, authenticated, service_role;
grant execute on function public.ai_budget_reserve(bigint, bigint, integer) to app_system;
grant execute on function public.ai_budget_release(uuid) to app_system;

-- Re-assert the invariants this migration must not break.
do $$
begin
  if exists (select from information_schema.role_table_grants
              where table_schema = 'public' and table_name = 'ai_budget_reservations'
                and grantee in ('anon', 'authenticated', 'service_role', 'app_system', 'app_backend')) then
    raise exception 'no client role may have a privilege on ai_budget_reservations';
  end if;
  if has_function_privilege('anon', 'public.ai_budget_reserve(bigint,bigint,integer)', 'execute')
     or has_function_privilege('authenticated', 'public.ai_budget_reserve(bigint,bigint,integer)', 'execute')
     or has_function_privilege('app_backend', 'public.ai_budget_reserve(bigint,bigint,integer)', 'execute') then
    raise exception 'only app_system may reserve budget';
  end if;
end $$;
