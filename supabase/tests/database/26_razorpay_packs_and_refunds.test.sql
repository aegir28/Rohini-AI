-- Razorpay hardening (migration 20261103000001): the packs and their validation, the payment-notice trail, refunds that
-- may leave a debt, a purchase that pays the debt first, and who may do what. (The same checks passed as a rolled-back
-- dry-run on the real project before this file was written.)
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
  ('c5c5c5c5-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'p1@advisorai.test'),
  ('c5c5c5c5-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'p2@advisorai.test');

-- ── the packs ───────────────────────────────────────────────────────────────────────────────────
select is(jsonb_array_length(public.credit_packs_get()), 3, 'three placeholder packs are installed');
select is((select string_agg(e ->> 'id', ',' order by (e ->> 'credits')::int) from jsonb_array_elements(public.credit_packs_get()) e),
          'pack_1,pack_5,pack_20', 'with these ids');
select throws_ok($$select public.credit_packs_set('[]'::jsonb)$$, '23514', null, 'an empty list is refused');
select throws_ok($$select public.credit_packs_set('{}'::jsonb)$$, '23514', null, 'a non-list is refused');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"price_paise":5000}]'::jsonb)$$, '23514', null, 'a pack needs a label');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":0,"price_paise":5000,"label":"x"}]'::jsonb)$$, '23514', null, 'credits start at 1');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"price_paise":99,"label":"x"}]'::jsonb)$$, '23514', null, 'a price below 100 paise is refused');
select throws_ok($$select public.credit_packs_set('[{"id":"A","credits":1,"price_paise":5000,"label":"x"}]'::jsonb)$$, '23514', null, 'an id is a lowercase slug');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":"1","price_paise":5000,"label":"x"}]'::jsonb)$$, '23514', null, 'numbers must be numbers');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1.5,"price_paise":5000,"label":"x"}]'::jsonb)$$, '23514', null, 'whole credits only');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"price_paise":5000,"label":"x"},{"id":"a","credits":2,"price_paise":9000,"label":"y"}]'::jsonb)$$, '23514', null, 'ids are unique');
select is(jsonb_array_length(public.credit_packs_get()), 3, 'refusals change nothing');
select is(jsonb_array_length(public.credit_packs_set('[{"id":"starter","credits":2,"price_paise":9900,"label":"2 credits"}]'::jsonb)), 1, 'a valid replacement is accepted');

-- ── a purchase, a refund that leaves a debt, and the debt paid first ───────────────────────────
select public.credit_order_create_pack('c5c5c5c5-0000-4000-8000-000000000001', 'order_pg5000001', 'pack_5', 5, 22500);
select is((select pack_id from public.credit_orders where provider_order_id = 'order_pg5000001'), 'pack_5', 'the order remembers its pack');
select * from public.credit_order_mark_paid('order_pg5000001', 'pay_pg5000001', 22500);
select is(public.credits_balance('c5c5c5c5-0000-4000-8000-000000000001'), 6, 'signup 1 + pack of 5');
select public.credits_apply('c5c5c5c5-0000-4000-8000-000000000001', -6, 'analysis', 'run:55555555-5555-4555-8555-555555555555');
select is(public.credits_balance('c5c5c5c5-0000-4000-8000-000000000001'), 0, 'all spent');

select is((select o_removed from public.credit_order_refund('order_pg5000001', 'rfnd_pg500001', 22500)), 5, 'a full refund takes back 5');
select is(public.credits_balance('c5c5c5c5-0000-4000-8000-000000000001'), -5, 'and leaves a debt');
select is((select o_new from public.credit_order_refund('order_pg5000001', 'rfnd_pg500001', 22500)), false, 'the same refund id again is not new');
select is(public.credits_balance('c5c5c5c5-0000-4000-8000-000000000001'), -5, 'and changes nothing');
select is((select count(*)::int from public.credit_ledger where ref = 'payment_refund:rfnd_pg500001'), 1, 'one ledger row for the refund');
select is((select reason from public.credit_ledger where ref = 'payment_refund:rfnd_pg500001'), 'refund', 'with the reason refund');
select throws_ok($$select public.credits_apply('c5c5c5c5-0000-4000-8000-000000000001', -1, 'analysis', 'run:66666666-6666-4666-8666-666666666666')$$, 'CR001', 'insufficient_credits', 'a spend is refused while in debt');
select public.credit_order_create_pack('c5c5c5c5-0000-4000-8000-000000000001', 'order_pg5000002', 'pack_1', 1, 5000);
select * from public.credit_order_mark_paid('order_pg5000002', 'pay_pg5000002', 5000);
select is(public.credits_balance('c5c5c5c5-0000-4000-8000-000000000001'), -4, 'a purchase while in debt pays the debt first');
select throws_ok($$select public.credits_apply('c5c5c5c5-0000-4000-8000-000000000001', -1, 'analysis', 'run:77777777-7777-4777-8777-777777777777')$$, 'CR001', 'insufficient_credits', 'and spending stays blocked until the balance is positive');
select public.credit_order_create_pack('c5c5c5c5-0000-4000-8000-000000000001', 'order_pg5000003', 'pack_20', 20, 80000);
select * from public.credit_order_mark_paid('order_pg5000003', 'pay_pg5000003', 80000);
select is(public.credits_balance('c5c5c5c5-0000-4000-8000-000000000001'), 16, 'a larger purchase clears the debt');
select is(public.credits_apply('c5c5c5c5-0000-4000-8000-000000000001', -1, 'analysis', 'run:88888888-8888-4888-8888-888888888888'), 15, 'and spending works again');

-- ── partial refunds add up and never exceed the order ──────────────────────────────────────────
select public.credit_order_create_pack('c5c5c5c5-0000-4000-8000-000000000002', 'order_pg5000004', 'pack_5', 5, 22500);
select * from public.credit_order_mark_paid('order_pg5000004', 'pay_pg5000004', 22500);
select is((select o_removed from public.credit_order_refund('order_pg5000004', 'rfnd_pg500002', 4500)), 1, '20% of the order takes 1 credit');
select is((select o_removed from public.credit_order_refund('order_pg5000004', 'rfnd_pg500003', 4500)), 1, 'the next 20% takes 1 more');
select is((select o_removed from public.credit_order_refund('order_pg5000004', 'rfnd_pg500004', 2000)), 0, 'a small one does not reach the next credit');
select is((select count(*)::int from public.credit_ledger where ref = 'payment_refund:rfnd_pg500004'), 0, 'and writes no ledger row');
select is((select count(*)::int from public.credit_refunds where provider_refund_id = 'rfnd_pg500004'), 1, 'but the refund is recorded');
select is((select o_removed from public.credit_order_refund('order_pg5000004', 'rfnd_pg500005', 999999)), 3, 'the rest is capped at the order');
select is(public.credits_balance('c5c5c5c5-0000-4000-8000-000000000002'), 1, 'the account is back to its signup credit');
select throws_ok($$select * from public.credit_order_refund('order_unknown000', 'rfnd_pg500006', 100)$$, 'CR002', 'order_not_found', 'a refund for an unknown order is refused');
select public.credit_order_create_pack('c5c5c5c5-0000-4000-8000-000000000002', 'order_pg5000005', 'pack_1', 1, 5000);
select throws_ok($$select * from public.credit_order_refund('order_pg5000005', 'rfnd_pg500007', 5000)$$, 'CR004', 'order_not_paid', 'a refund for an unpaid order is refused');
select throws_ok($$select * from public.credit_order_refund('order_pg5000004', 'rfnd_pg500008', 0)$$, '23514', null, 'a zero refund is refused');

-- ── payment notices: recorded once ─────────────────────────────────────────────────────────────
select is(public.credit_event_record('evt_pg_1', 'payment.failed', 'order_pg5000005', 'pay_pgfail001'), true, 'a new notice is recorded');
select is(public.credit_event_record('evt_pg_1', 'payment.failed', 'order_pg5000005', 'pay_pgfail001'), false, 'a repeat is not');
select is((select status from public.credit_orders where provider_order_id = 'order_pg5000005'), 'created', 'a failed payment leaves the order unpaid');

-- ── who may do what ─────────────────────────────────────────────────────────────────────────────
select is(tests.try_as('c5c5c5c5-0000-4000-8000-000000000001', 'select * from public.credit_refunds'), 'err:42501', 'a person cannot read refunds');
select is(tests.try_as('c5c5c5c5-0000-4000-8000-000000000001', 'select * from public.credit_payment_events'), 'err:42501', 'nor payment notices');
select is(tests.try_as('c5c5c5c5-0000-4000-8000-000000000001', 'select packs from public.credit_settings'), 'err:42501', 'nor the settings');
select is(tests.try_as('c5c5c5c5-0000-4000-8000-000000000001', $$select public.credit_packs_set('[]'::jsonb)$$), 'err:42501', 'nor change the packs');
select is(tests.try_as('c5c5c5c5-0000-4000-8000-000000000001', $$select * from public.credit_order_refund('order_pg5000004', 'rfnd_x', 100)$$), 'err:42501', 'nor refund');
select is(tests.try_as(null, $$select public.credit_event_record('e', 't', null, null)$$, 'anon'), 'err:42501', 'anonymous callers cannot record notices');
select is(tests.try_as(null, $$select public.credit_packs_get()$$, 'app_system'), 'ok:1', 'the system role can read the packs');
select is((select bool_and(relrowsecurity and relforcerowsecurity) from pg_class where oid in ('public.credit_refunds'::regclass, 'public.credit_payment_events'::regclass)), true, 'row security is on and forced');

select * from finish();
rollback;
