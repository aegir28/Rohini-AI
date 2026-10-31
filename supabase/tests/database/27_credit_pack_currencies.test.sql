-- Credit packs in INR and USD (migration 20261104000001 plus the final prices of 20261105000001): the six prices, strict validation, orders priced from the
-- packs, payments and refunds checked for currency, USD refunds and debt, and who may do what.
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
  ('c6c6c6c6-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'q1@advisorai.test'),
  ('c6c6c6c6-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'q2@advisorai.test');

-- ── the six final prices ────────────────────────────────────────────────────────────────────────
select is(jsonb_array_length(public.credit_packs_get()), 3, 'three packs are on sale');
select is((select string_agg((e ->> 'id') || ':' || (e ->> 'credits') || ':' || (e ->> 'label'), ',' order by (e ->> 'credits')::int)
             from jsonb_array_elements(public.credit_packs_get()) e),
          'pack_1:1:Single,pack_5:5:Family,pack_20:20:Care', 'Single 1, Family 5, Care 20 reports');
select is((select (e -> 'prices' ->> 'INR')::int from jsonb_array_elements(public.credit_packs_get()) e where e ->> 'id' = 'pack_1'), 19900, 'Single is 19900 paise');
select is((select (e -> 'prices' ->> 'INR')::int from jsonb_array_elements(public.credit_packs_get()) e where e ->> 'id' = 'pack_5'), 79900, 'Family is 79900 paise');
select is((select (e -> 'prices' ->> 'INR')::int from jsonb_array_elements(public.credit_packs_get()) e where e ->> 'id' = 'pack_20'), 249900, 'Care is 249900 paise');
select is((select (e -> 'prices' ->> 'USD')::int from jsonb_array_elements(public.credit_packs_get()) e where e ->> 'id' = 'pack_1'), 199, 'Single is 199 cents');
select is((select (e -> 'prices' ->> 'USD')::int from jsonb_array_elements(public.credit_packs_get()) e where e ->> 'id' = 'pack_5'), 799, 'Family is 799 cents');
select is((select (e -> 'prices' ->> 'USD')::int from jsonb_array_elements(public.credit_packs_get()) e where e ->> 'id' = 'pack_20'), 2499, 'Care is 2499 cents');

-- ── strict validation ───────────────────────────────────────────────────────────────────────────
select throws_ok($$select public.credit_packs_set('[]'::jsonb)$$, '23514', null, 'an empty list is refused');
select throws_ok($$select public.credit_packs_set('{}'::jsonb)$$, '23514', null, 'a non-list is refused');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"label":"x","price_paise":19900}]'::jsonb)$$, '23514', null, 'the old shape (price_paise) is refused');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"label":"x","prices":{"INR":19900}}]'::jsonb)$$, '23514', null, 'a missing currency is refused');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"label":"x","prices":{"INR":19900,"USD":199,"EUR":600}}]'::jsonb)$$, '23514', null, 'a third currency is refused');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"label":"x","prices":{"INR":99,"USD":199}}]'::jsonb)$$, '23514', null, 'INR below 100 paise is refused');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"label":"x","prices":{"INR":10000001,"USD":199}}]'::jsonb)$$, '23514', null, 'INR above 10,000,000 paise is refused');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"label":"x","prices":{"INR":19900,"USD":49}}]'::jsonb)$$, '23514', null, 'USD below 50 cents is refused');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"label":"x","prices":{"INR":19900,"USD":1000001}}]'::jsonb)$$, '23514', null, 'USD above 1,000,000 cents is refused');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"label":"x","prices":{"INR":19900,"USD":6.99}}]'::jsonb)$$, '23514', null, 'a fractional price is refused');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"label":"x","prices":{"INR":"19900","USD":199}}]'::jsonb)$$, '23514', null, 'a price must be a number');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"label":"x","prices":[19900,199]}]'::jsonb)$$, '23514', null, 'prices must be an object');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":0,"label":"x","prices":{"INR":19900,"USD":199}}]'::jsonb)$$, '23514', null, 'credits start at 1');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":101,"label":"x","prices":{"INR":19900,"USD":199}}]'::jsonb)$$, '23514', null, 'credits stop at 100');
select throws_ok($$select public.credit_packs_set('[{"id":"A","credits":1,"label":"x","prices":{"INR":19900,"USD":199}}]'::jsonb)$$, '23514', null, 'an id is a lowercase slug');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"label":"","prices":{"INR":19900,"USD":199}}]'::jsonb)$$, '23514', null, 'a label is not empty');
select throws_ok($$select public.credit_packs_set('[{"id":"a","credits":1,"label":"x","prices":{"INR":19900,"USD":199}},{"id":"a","credits":2,"label":"y","prices":{"INR":19900,"USD":999}}]'::jsonb)$$, '23514', null, 'ids are unique');
select is(jsonb_array_length(public.credit_packs_get()), 3, 'the refusals changed nothing');
select throws_ok($$insert into public.credit_orders (owner_user_id, provider_order_id, quantity, amount_paise, currency) values ('c6c6c6c6-0000-4000-8000-000000000001', 'order_pq0000000', 1, 199, 'EUR')$$, '23514', null, 'an order cannot be in a third currency');

-- ── orders are priced from the packs ────────────────────────────────────────────────────────────
select ok(public.credit_order_create_priced('c6c6c6c6-0000-4000-8000-000000000001', 'order_pq0000001', 'pack_5', 'INR', 5, 79900) is not null, 'an INR order at the pack price is created');
select ok(public.credit_order_create_priced('c6c6c6c6-0000-4000-8000-000000000001', 'order_pq0000002', 'pack_5', 'USD', 5, 799) is not null, 'a USD order at the pack price is created');
select is((select currency || ':' || amount_paise from public.credit_orders where provider_order_id = 'order_pq0000002'), 'USD:799', 'and records its currency and amount');
select throws_ok($$select public.credit_order_create_priced('c6c6c6c6-0000-4000-8000-000000000001', 'order_pq0000003', 'pack_5', 'USD', 5, 79900)$$, 'CR005', 'pack_price_mismatch', 'an INR amount cannot be used for a USD order');
select throws_ok($$select public.credit_order_create_priced('c6c6c6c6-0000-4000-8000-000000000001', 'order_pq0000004', 'pack_5', 'INR', 5, 100)$$, 'CR005', 'pack_price_mismatch', 'a cheaper amount is refused');
select throws_ok($$select public.credit_order_create_priced('c6c6c6c6-0000-4000-8000-000000000001', 'order_pq0000005', 'pack_5', 'INR', 20, 79900)$$, 'CR005', 'pack_price_mismatch', 'more reports than the pack gives are refused');
select throws_ok($$select public.credit_order_create_priced('c6c6c6c6-0000-4000-8000-000000000001', 'order_pq0000006', 'pack_999', 'INR', 1, 19900)$$, 'CR005', 'pack_price_mismatch', 'an unknown pack is refused');
select throws_ok($$select public.credit_order_create_priced('c6c6c6c6-0000-4000-8000-000000000001', 'order_pq0000007', 'pack_1', 'EUR', 1, 600)$$, 'CR005', 'pack_price_mismatch', 'an unknown currency is refused');

-- ── a payment must match the order's amount AND currency ────────────────────────────────────────
select throws_ok($$select * from public.credit_order_mark_paid_checked('order_pq0000002', 'pay_pq0000002', 799, 'INR')$$, 'CR006', 'currency_mismatch', 'a payment in the wrong currency is refused');
select throws_ok($$select * from public.credit_order_mark_paid_checked('order_pq0000002', 'pay_pq0000002', 79900, 'USD')$$, 'CR003', 'amount_mismatch', 'a wrong amount is refused');
select throws_ok($$select * from public.credit_order_mark_paid_checked('order_unknown000', 'pay_pq0000009', 799, 'USD')$$, 'CR002', 'order_not_found', 'an unknown order is refused');
select is(public.credits_balance('c6c6c6c6-0000-4000-8000-000000000001'), 1, 'and none of that added anything');
select is((select newly_paid from public.credit_order_mark_paid_checked('order_pq0000002', 'pay_pq0000002', 799, 'USD')), true, 'the right USD payment is credited');
select is(public.credits_balance('c6c6c6c6-0000-4000-8000-000000000001'), 6, 'with 5 reports');
select is((select newly_paid from public.credit_order_mark_paid_checked('order_pq0000002', 'pay_pq0000002', 799, 'USD')), false, 'a repeat adds nothing');
select is(public.credits_balance('c6c6c6c6-0000-4000-8000-000000000001'), 6, 'and the balance stays');

-- ── USD refunds: partial, repeated, capped, and a debt ──────────────────────────────────────────
select throws_ok($$select * from public.credit_order_refund_checked('order_pq0000002', 'rfnd_pq0001', 500, 'INR')$$, 'CR006', 'currency_mismatch', 'a refund in the wrong currency takes nothing');
select is((select o_removed from public.credit_order_refund_checked('order_pq0000002', 'rfnd_pq0002', 160, 'USD')), 1, '$1.60 of $7.99 takes back 1 report (floor of 5 x 160/799)');
select is(public.credits_balance('c6c6c6c6-0000-4000-8000-000000000001'), 5, 'leaving 5');
select is((select o_new from public.credit_order_refund_checked('order_pq0000002', 'rfnd_pq0002', 160, 'USD')), false, 'the same refund id again is not new');
select is(public.credits_balance('c6c6c6c6-0000-4000-8000-000000000001'), 5, 'and changes nothing');
select is((select o_removed from public.credit_order_refund_checked('order_pq0000002', 'rfnd_pq0003', 100, 'USD')), 0, '$1.00 more (cumulative $2.60 of $7.99) does not reach the next report');
select is((select o_removed from public.credit_order_refund_checked('order_pq0000002', 'rfnd_pq0004', 150, 'USD')), 1, '$1.50 more (cumulative $4.10) takes the second report');
select public.credits_apply('c6c6c6c6-0000-4000-8000-000000000001', -4, 'analysis', 'run:99999999-9999-4999-8999-999999999999');
select is(public.credits_balance('c6c6c6c6-0000-4000-8000-000000000001'), 0, 'the rest is spent');
select is((select o_removed from public.credit_order_refund_checked('order_pq0000002', 'rfnd_pq0005', 999999, 'USD')), 3, 'refunding the rest (capped at the order) takes the remaining 3');
select is(public.credits_balance('c6c6c6c6-0000-4000-8000-000000000001'), -3, 'which leaves a debt of 3');
select throws_ok($$select public.credits_apply('c6c6c6c6-0000-4000-8000-000000000001', -1, 'analysis', 'run:aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa')$$, 'CR001', 'insufficient_credits', 'a spend is refused while in debt');
select ok(public.credit_order_create_priced('c6c6c6c6-0000-4000-8000-000000000001', 'order_pq0000010', 'pack_1', 'USD', 1, 199) is not null, 'a Single report is ordered in USD');
select * from public.credit_order_mark_paid_checked('order_pq0000010', 'pay_pq0000010', 199, 'USD');
select is(public.credits_balance('c6c6c6c6-0000-4000-8000-000000000001'), -2, 'a purchase pays the debt first (-3 + 1)');
select ok(public.credit_order_create_priced('c6c6c6c6-0000-4000-8000-000000000001', 'order_pq0000011', 'pack_5', 'INR', 5, 79900) is not null, 'a Family pack is ordered in INR');
select * from public.credit_order_mark_paid_checked('order_pq0000011', 'pay_pq0000011', 79900, 'INR');
select is(public.credits_balance('c6c6c6c6-0000-4000-8000-000000000001'), 3, 'and clears it (-2 + 5)');
select is(public.credits_apply('c6c6c6c6-0000-4000-8000-000000000001', -1, 'analysis', 'run:bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb'), 2, 'spending works again');

-- ── INR refunds still behave as before ──────────────────────────────────────────────────────────
select throws_ok($$select * from public.credit_order_refund_checked('order_pq0000001', 'rfnd_pq0006', 15980, 'INR')$$, 'CR004', 'order_not_paid', 'refunding an unpaid order is refused');
select * from public.credit_order_mark_paid_checked('order_pq0000001', 'pay_pq0000001', 79900, 'INR');
select is((select o_removed from public.credit_order_refund_checked('order_pq0000001', 'rfnd_pq0007', 15980, 'INR')), 1, 'Rs 159.80 of Rs 799 (20%) takes back 1 report');

-- ── who may do what ─────────────────────────────────────────────────────────────────────────────
select is(tests.try_as('c6c6c6c6-0000-4000-8000-000000000001', $$select public.credit_order_create_priced('c6c6c6c6-0000-4000-8000-000000000001', 'order_x', 'pack_1', 'INR', 1, 19900)$$), 'err:42501', 'a person cannot create priced orders');
select is(tests.try_as('c6c6c6c6-0000-4000-8000-000000000001', $$select * from public.credit_order_mark_paid_checked('order_pq0000001', 'p', 79900, 'INR')$$), 'err:42501', 'nor mark one paid');
select is(tests.try_as('c6c6c6c6-0000-4000-8000-000000000001', $$select * from public.credit_order_refund_checked('order_pq0000001', 'r', 1, 'INR')$$), 'err:42501', 'nor refund one');
select is(tests.try_as(null, $$select * from public.credit_order_refund_checked('order_pq0000001', 'r', 1, 'INR')$$, 'anon'), 'err:42501', 'anonymous callers cannot either');
select is(tests.try_as(null, $$select public.credit_packs_get()$$, 'app_system'), 'ok:1', 'the system role reads the packs');

select * from finish();
rollback;
