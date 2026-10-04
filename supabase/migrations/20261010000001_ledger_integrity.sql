-- Accounting integrity (ADR 0012, accounting invariant): a model call whose cost cannot be durably recorded must
-- never silently become an under-spent budget.
--
--   model_usage.entry_key        one ledger row per gateway call attempt, however many times the write is retried:
--                                the sink writes with ON CONFLICT DO NOTHING, so retrying an UNCERTAIN write (the
--                                answer was lost, the row may or may not exist) can never double-count.
--   ai_budget_hold(token)        when the usage row cannot be written, the call's reservation is HELD: it stops
--                                expiring (expires_at = infinity) and keeps counting against the budget until a
--                                person reconciles it (insert the missing row, then ai_budget_release). The
--                                reservation is the call's WORST-CASE cost, so a hold can only over-count.
-- Only app_system can execute the new function, exactly like reserve/release; nobody gets a table privilege.
alter table public.model_usage
  add column entry_key text check (entry_key is null or entry_key ~ '^[A-Za-z0-9_.:-]{1,160}$');
create unique index model_usage_entry_key_uniq on public.model_usage (entry_key) where entry_key is not null;

alter table public.ai_budget_reservations add column held boolean not null default false;

create function public.ai_budget_hold(p_token uuid) returns void
language sql security definer set search_path = '' as $$
  update public.ai_budget_reservations set held = true, expires_at = 'infinity' where id = p_token;
$$;
revoke all on function public.ai_budget_hold(uuid) from public, anon, authenticated, service_role;
grant execute on function public.ai_budget_hold(uuid) to app_system;

do $$
begin
  if has_function_privilege('anon', 'public.ai_budget_hold(uuid)', 'execute')
     or has_function_privilege('authenticated', 'public.ai_budget_hold(uuid)', 'execute')
     or has_function_privilege('app_backend', 'public.ai_budget_hold(uuid)', 'execute') then
    raise exception 'only app_system may hold a budget reservation';
  end if;
  if exists (select from information_schema.role_table_grants
              where table_schema = 'public' and table_name = 'ai_budget_reservations'
                and grantee in ('anon', 'authenticated', 'service_role', 'app_system', 'app_backend')) then
    raise exception 'no client role may have a privilege on ai_budget_reservations';
  end if;
end $$;
