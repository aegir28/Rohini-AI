-- Google Play Billing (migration 20261106000001): the product mapping, a purchase credited once, replay and wrong-account
-- refusals, a voided purchase taken back once (with a debt), the audit trail, and who may run what.
-- NOT YET RUN: Postgres/pgTAP cannot run in the build environment; it is run in the migration dry-run (phase 3).
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

do $$ begin execute format('grant app_system, app_backend to %I', current_user); end $$;

insert into auth.users (id, aud, role, email) values
  ('d6d6d6d6-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'gp1@advisorai.test'),
  ('d6d6d6d6-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'gp2@advisorai.test');

-- ── the mapping ────────────────────────────────────────────────────────────────────────────────
select is(public.credit_play_products_get() ->> 'pack_5', 'rohini_family', 'Family is sold as rohini_family');
select is(public.credit_play_products_get() ->> 'pack_1', 'rohini_single', 'Single as rohini_single');
select is(public.credit_play_products_get() ->> 'pack_20', 'rohini_care', 'Care as rohini_care');
select throws_ok($$update public.credit_settings set play_products = '{}'::jsonb$$, '23514', null, 'an empty mapping is refused');
select throws_ok($$update public.credit_settings set play_products = '{"pack_1":"x"}'::jsonb$$, '23514', null, 'a short product id is refused');
select throws_ok($$update public.credit_settings set play_products = '{"pack_1":"same_id","pack_5":"same_id"}'::jsonb$$, '23514', null, 'two packs on one product are refused');

-- ── a purchase credits once ────────────────────────────────────────────────────────────────────
select is((select o_new from public.credit_play_purchase_apply('d6d6d6d6-0000-4000-8000-000000000001', 'GPA.1111-0000-0000-00001', 'hash_token_one', 'pack_5', 'rohini_family')), true, 'a new purchase is new');
select is(public.credits_balance('d6d6d6d6-0000-4000-8000-000000000001'), 6, 'signup 1 + 5 reports');
select is((select o_new from public.credit_play_purchase_apply('d6d6d6d6-0000-4000-8000-000000000001', 'GPA.1111-0000-0000-00001', 'hash_token_one', 'pack_5', 'rohini_family')), false, 'the same purchase again is not new');
select is(public.credits_balance('d6d6d6d6-0000-4000-8000-000000000001'), 6, 'and adds nothing');
select is((select count(*)::int from public.credit_ledger where ref = 'play:GPA.1111-0000-0000-00001'), 1, 'one ledger row');
select throws_ok($$select * from public.credit_play_purchase_apply('d6d6d6d6-0000-4000-8000-000000000002', 'GPA.1111-0000-0000-00001', 'hash_token_one', 'pack_5', 'rohini_family')$$, 'CR007', 'order_owner_mismatch', 'another account cannot claim the order');
select throws_ok($$select * from public.credit_play_purchase_apply('d6d6d6d6-0000-4000-8000-000000000002', 'GPA.2222-0000-0000-00002', 'hash_token_one', 'pack_5', 'rohini_family')$$, '23505', null, 'one token cannot credit two orders');
select throws_ok($$select * from public.credit_play_purchase_apply('d6d6d6d6-0000-4000-8000-000000000002', 'GPA.3333-0000-0000-00003', 'hash_token_three', 'pack_5', 'rohini_single')$$, 'CR005', 'pack_unknown', 'a product that does not match the pack is refused');
select is(public.credits_balance('d6d6d6d6-0000-4000-8000-000000000002'), 1, 'refusals add nothing');

-- ── a voided purchase is taken back once, and may leave a debt ──────────────────────────────────
select public.credits_apply('d6d6d6d6-0000-4000-8000-000000000001', -6, 'analysis', 'run:99999999-9999-4999-8999-999999999991');
select is((select o_removed from public.credit_play_purchase_void('GPA.1111-0000-0000-00001', 'gp:GPA.1111-0000-0000-00001')), 5, 'a void takes back the 5 reports');
select is(public.credits_balance('d6d6d6d6-0000-4000-8000-000000000001'), -5, 'and leaves a debt');
select is((select o_new from public.credit_play_purchase_void('GPA.1111-0000-0000-00001', 'gp:GPA.1111-0000-0000-00001')), false, 'the same void again is not new');
select is(public.credits_balance('d6d6d6d6-0000-4000-8000-000000000001'), -5, 'and takes nothing more');
select is((select o_removed from public.credit_play_purchase_void('GPA.1111-0000-0000-00001', 'gp:another')), 0, 'a second void id cannot exceed the order');
select throws_ok($$select * from public.credit_play_purchase_void('GPA.unknown', 'gp:x')$$, 'CR002', 'order_not_found', 'an unknown order is refused');

-- ── the audit trail ────────────────────────────────────────────────────────────────────────────
select is(public.credit_play_event_record('ev-1', 'purchase', 'GPA.1111-0000-0000-00001', 'hash_token_one'), true, 'a new notice is recorded');
select is(public.credit_play_event_record('ev-1', 'purchase', 'GPA.1111-0000-0000-00001', 'hash_token_one'), false, 'the same notice again is not new');

-- ── who may run what ───────────────────────────────────────────────────────────────────────────
select is(has_function_privilege('authenticated', 'public.credit_play_purchase_apply(uuid, text, text, text, text)', 'execute'), false, 'signed-in users cannot add reports');
select is(has_function_privilege('anon', 'public.credit_play_purchase_void(text, text, integer)', 'execute'), false, 'nor take them back');
select is(has_function_privilege('app_system', 'public.credit_play_purchase_apply(uuid, text, text, text, text)', 'execute'), true, 'the backend role can');
select is(has_function_privilege('service_role', 'public.credit_play_event_record(text, text, text, text)', 'execute'), false, 'service_role cannot');

select * from finish();
rollback;
