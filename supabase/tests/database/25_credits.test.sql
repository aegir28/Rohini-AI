-- credits: the signup grant, owner-only reads, no direct writes, the append-only ledger, idempotent refs,
-- the floor at zero, refunds and paid orders.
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
  ('c4c4c4c4-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'k1@advisorai.test'),
  ('c4c4c4c4-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'k2@advisorai.test');

-- ── every new account gets exactly the signup grant (1 by default) ──────────────────────────────
select is(public.credits_balance('c4c4c4c4-0000-4000-8000-000000000001'), 1, 'a new account has one credit');
select is((select count(*)::int from public.credit_ledger
            where owner_user_id = 'c4c4c4c4-0000-4000-8000-000000000001' and reason = 'signup'), 1, 'one signup row');

-- ── reading: own rows only; writing: never directly ─────────────────────────────────────────────
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', 'select * from public.credit_ledger'), 'ok:1', 'a person reads their own ledger');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000002', $$select * from public.credit_ledger where owner_user_id = 'c4c4c4c4-0000-4000-8000-000000000001'$$), 'ok:0', 'but not anyone else''s');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$insert into public.credit_ledger (owner_user_id, delta, reason, ref) values ('c4c4c4c4-0000-4000-8000-000000000001', 50, 'admin_grant', 'self')$$), 'err:42501', 'a person cannot add credits to themselves');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$update public.credit_ledger set delta = 100$$), 'err:42501', 'nor edit the ledger');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', $$select public.credits_apply('c4c4c4c4-0000-4000-8000-000000000001', 5, 'admin_grant', 'x1')$$), 'err:42501', 'nor call the writer');
select is(tests.try_as('c4c4c4c4-0000-4000-8000-000000000001', 'select * from public.credit_settings'), 'err:42501', 'the settings are not readable by a person');
select is(tests.try_as(null, 'select * from public.credit_ledger', 'anon'), 'err:42501', 'anonymous callers see nothing');

-- ── the system path: spend, floor, idempotency, refund ──────────────────────────────────────────
select is(tests.try_as(null, $$select public.credits_apply('c4c4c4c4-0000-4000-8000-000000000001', -1, 'analysis', 'run:11111111-1111-4111-8111-111111111111')$$, 'app_system'), 'ok:1', 'the system can spend');
select is(public.credits_balance('c4c4c4c4-0000-4000-8000-000000000001'), 0, 'the credit is spent');
select is(public.credits_apply('c4c4c4c4-0000-4000-8000-000000000001', -1, 'analysis', 'run:11111111-1111-4111-8111-111111111111'), 0, 'the same run is not charged twice');
select throws_ok($$select public.credits_apply('c4c4c4c4-0000-4000-8000-000000000001', -1, 'analysis', 'run:22222222-2222-4222-8222-222222222222')$$, 'CR001', 'insufficient_credits', 'cannot go below zero');
select is(public.credits_refund_run('11111111-1111-4111-8111-111111111111'), 1, 'a failed run is refunded');
select is(public.credits_refund_run('11111111-1111-4111-8111-111111111111'), 0, 'only once');
select is(public.credits_refund_run('33333333-3333-4333-8333-333333333333'), 0, 'a run that was never charged gives nothing back');
select is(public.credits_balance('c4c4c4c4-0000-4000-8000-000000000001'), 1, 'the balance is back to one');

-- ── paid orders: credited once, the amount must match, strangers are unknown ────────────────────
select public.credit_order_create('c4c4c4c4-0000-4000-8000-000000000001', 'order_pgtap000001', 3, 15000);
select is(public.credit_order_owner('order_pgtap000001'), 'c4c4c4c4-0000-4000-8000-000000000001'::uuid, 'the order knows its owner');
select is(public.credit_order_owner('order_unknown0001'), null, 'an unknown order has none');
select throws_ok($$select * from public.credit_order_mark_paid('order_pgtap000001', 'pay_pgtap0000001', 100)$$, null, null, 'a wrong amount is refused');
select is(public.credits_balance('c4c4c4c4-0000-4000-8000-000000000001'), 1, 'and credits nothing');
select * from public.credit_order_mark_paid('order_pgtap000001', 'pay_pgtap0000001', 15000);
select is(public.credits_balance('c4c4c4c4-0000-4000-8000-000000000001'), 4, 'the paid order adds its credits');
select * from public.credit_order_mark_paid('order_pgtap000001', 'pay_pgtap0000001', 15000);
select is(public.credits_balance('c4c4c4c4-0000-4000-8000-000000000001'), 4, 'a second notice adds nothing');

-- ── the signup grant is adjustable, and new accounts follow it ──────────────────────────────────
select public.credit_settings_set(2);
insert into auth.users (id, aud, role, email) values
  ('c4c4c4c4-0000-4000-8000-000000000003', 'authenticated', 'authenticated', 'k3@advisorai.test');
select is(public.credits_balance('c4c4c4c4-0000-4000-8000-000000000003'), 2, 'a later account gets the new grant');
select is(public.credits_balance('c4c4c4c4-0000-4000-8000-000000000002'), 1, 'earlier accounts are unchanged');

select * from finish();
rollback;
