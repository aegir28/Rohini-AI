-- Cross-process budget reservation: only app_system can reserve, only through the two functions, atomically.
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

-- ── The table is closed to every client role ────────────────────────────────────────────────────
select is(tests.try_as('app_system', 'select * from public.ai_budget_reservations'), 'err:42501', 'app_system cannot read reservations');
select is(tests.try_as('app_system', $$insert into public.ai_budget_reservations (micro_usd, expires_at) values (1, now() + interval '1 hour')$$), 'err:42501', 'app_system cannot insert reservations directly');
select is(tests.try_as('app_system', 'delete from public.ai_budget_reservations'), 'err:42501', 'app_system cannot delete reservations directly');
select is(tests.try_as('authenticated', 'select * from public.ai_budget_reservations'), 'err:42501', 'authenticated cannot read reservations');
select is(tests.try_as('anon', 'select * from public.ai_budget_reservations'), 'err:42501', 'anon cannot read reservations');
select is(tests.try_as('app_backend', 'select * from public.ai_budget_reservations'), 'err:42501', 'app_backend (user path) cannot read reservations');
select ok((select relrowsecurity and relforcerowsecurity from pg_class where oid = 'public.ai_budget_reservations'::regclass), 'RLS is enabled and forced on reservations');

-- ── Who may execute the functions ───────────────────────────────────────────────────────────────
select is(tests.try_as('app_system', 'select * from public.ai_budget_reserve(1, 1000000000000, 3600)'), 'ok:1', 'app_system can reserve');
select is(tests.try_as('app_backend', 'select * from public.ai_budget_reserve(1, 1000000000000, 3600)'), 'err:42501', 'app_backend cannot reserve');
select is(tests.try_as('authenticated', 'select * from public.ai_budget_reserve(1, 1000000000000, 3600)'), 'err:42501', 'authenticated cannot reserve');
select is(tests.try_as('anon', 'select * from public.ai_budget_reserve(1, 1000000000000, 3600)'), 'err:42501', 'anon cannot reserve');
select is(tests.try_as('anon', 'select public.ai_budget_release(gen_random_uuid())'), 'err:42501', 'anon cannot release');
select is(
  (select prosecdef and proconfig @> array['search_path=""'] from pg_proc where oid = 'public.ai_budget_reserve(bigint,bigint,integer)'::regprocedure),
  true, 'the reserve function is SECURITY DEFINER with an empty search_path');

-- ── Behaviour (as the owner) ────────────────────────────────────────────────────────────────────
delete from public.ai_budget_reservations;
create temp table spent_now as select coalesce(sum(cost_micro_usd), 0)::bigint as v from public.model_usage;
-- Usable budget = spent + 100: room for exactly two reservations of 50.
create temp table r1 as select * from public.ai_budget_reserve(50, (select v from spent_now) + 100, 3600);
create temp table r2 as select * from public.ai_budget_reserve(50, (select v from spent_now) + 100, 3600);
create temp table r3 as select * from public.ai_budget_reserve(50, (select v from spent_now) + 100, 3600);
select ok((select token is not null from r1) and (select token is not null from r2), 'two reservations fit the budget');
select ok((select token is null from r3), 'the third is refused: spent + in flight + estimate would pass the budget');
select is((select in_flight_micro_usd from r2), 100::bigint, 'in-flight includes the reservation just granted');
select is((select count(*)::int from public.ai_budget_reservations), 2, 'a refused request reserves nothing');

select public.ai_budget_release((select token from r1));
select ok((select token is not null from public.ai_budget_reserve(50, (select v from spent_now) + 100, 3600)), 'a released reservation frees its budget');

-- Expiry: a dead worker's reservation stops counting and is cleaned up.
update public.ai_budget_reservations set created_at = now() - interval '2 hours', expires_at = now() - interval '1 second';
select ok((select token is not null from public.ai_budget_reserve(100, (select v from spent_now) + 100, 3600)), 'expired reservations no longer hold budget');
select is((select count(*)::int from public.ai_budget_reservations), 1, 'expired reservations were removed');

-- Nonsense is refused by the database itself.
select throws_ok($$select * from public.ai_budget_reserve(0, 100, 3600)$$, '22023', null, 'a zero estimate is refused');
select throws_ok($$select * from public.ai_budget_reserve(1, 0, 3600)$$, '22023', null, 'a zero budget is refused');
select throws_ok($$select * from public.ai_budget_reserve(1, 100, 5)$$, '22023', null, 'a ttl under a minute is refused');
select throws_ok($$insert into public.ai_budget_reservations (micro_usd, expires_at) values (0, now() + interval '1 hour')$$, '23514', null, 'the table refuses a non-positive reservation');

-- ── Held reservations (a call whose cost could not be recorded): they keep counting, forever, until reconciled ──
select is(tests.try_as('app_system', 'select public.ai_budget_hold(gen_random_uuid())'), 'ok:1', 'app_system can hold');
select is(tests.try_as('app_backend', 'select public.ai_budget_hold(gen_random_uuid())'), 'err:42501', 'app_backend cannot hold');
select is(tests.try_as('authenticated', 'select public.ai_budget_hold(gen_random_uuid())'), 'err:42501', 'authenticated cannot hold');
select is(tests.try_as('anon', 'select public.ai_budget_hold(gen_random_uuid())'), 'err:42501', 'anon cannot hold');

delete from public.ai_budget_reservations;
create temp table h1 as select * from public.ai_budget_reserve(60, (select v from spent_now) + 100, 3600);
select public.ai_budget_hold((select token from h1));
select ok((select held and expires_at = 'infinity' from public.ai_budget_reservations where id = (select token from h1)), 'a held reservation never expires');
select ok((select token is null from public.ai_budget_reserve(60, (select v from spent_now) + 100, 3600)), 'a held reservation still counts against the budget');
select ok((select token is not null from public.ai_budget_reserve(40, (select v from spent_now) + 100, 3600)), 'only what is left is available');
update public.ai_budget_reservations set created_at = now() - interval '5 years' where held;
select is((select count(*)::int from public.ai_budget_reservations where held), 1, 'a hold survives the expiry sweep, however old');
select public.ai_budget_release((select token from h1));
select is((select count(*)::int from public.ai_budget_reservations where held), 0, 'a person reconciles it with release');

-- ── The ledger keeps one row per entry_key ──────────────────────────────────────────────────────
select throws_ok($$insert into public.model_usage (owner_user_id, case_id, purpose, provider, model, tier, input_tokens, output_tokens, latency_ms, attempts, outcome, entry_key)
  values (gen_random_uuid(), gen_random_uuid(), 'x', 'fake', 'm', 1, 1, 1, 1, 1, 'success', 'bad key with spaces')$$, '23514', null, 'entry_key must match its pattern');

select * from finish();
rollback;
