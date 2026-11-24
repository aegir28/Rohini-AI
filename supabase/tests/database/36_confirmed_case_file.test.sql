-- Confirmed Case File v0: tables unreachable by every API role; the doctor path (peek, set, overall, list) is
-- app_system only; the owner reads only their own case's review; corrections feed an identity-free admin list.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

select has_table('public', 'case_share_fact_checks', 'the fact-checks table exists');
select has_table('public', 'case_share_fact_reviews', 'the reviews table exists');
select is(has_table_privilege('authenticated', 'public.case_share_fact_checks', 'select'), false, 'no role reads the checks table directly');
select is(has_table_privilege('app_system', 'public.case_share_fact_checks', 'select'), false, 'not even the system role');
select is(has_table_privilege('anon', 'public.case_share_fact_reviews', 'select'), false, 'nor anon the reviews table');
select is(has_function_privilege('app_system', 'public.case_share_peek(text)', 'execute'), true, 'the system role peeks');
select is(has_function_privilege('authenticated', 'public.case_share_peek(text)', 'execute'), false, 'a signed-in person cannot peek a token');
select is(has_function_privilege('anon', 'public.case_share_fact_set(text, text, text, text, text, text)', 'execute'), false, 'anon cannot write a fact check');
select is(has_function_privilege('authenticated', 'public.case_share_fact_set(text, text, text, text, text, text)', 'execute'), false, 'nor can a signed-in person');
select is(has_function_privilege('app_system', 'public.case_share_fact_set(text, text, text, text, text, text)', 'execute'), true, 'the system role writes');
select is(has_function_privilege('app_system', 'public.case_share_fact_overall(text, jsonb)', 'execute'), true, 'and records "looks right overall"');
select is(has_function_privilege('authenticated', 'public.case_fact_review_for_case(uuid)', 'execute'), true, 'the owner reads their own review');
select is(has_function_privilege('anon', 'public.case_fact_review_for_case(uuid)', 'execute'), false, 'anon cannot');
select is(has_function_privilege('authenticated', 'public.admin_list_fact_corrections(integer)', 'execute'), false, 'the corrections list is not for signed-in people');
select is(has_function_privilege('app_system', 'public.admin_list_fact_corrections(integer)', 'execute'), true, 'only the system role (API gates admins)');

insert into auth.users (id) values ('aaaaaaaa-3333-4000-8000-000000000001'), ('aaaaaaaa-3333-4000-8000-000000000002');
insert into public.patients (id, owner_user_id, age_years, sex) values ('dddddddd-3333-4000-8000-000000000001', 'aaaaaaaa-3333-4000-8000-000000000001', 40, 'F');
insert into public.cases (id, owner_user_id, patient_id, code, concern) values ('bbbbbbbb-3333-4000-8000-000000000001', 'aaaaaaaa-3333-4000-8000-000000000001', 'dddddddd-3333-4000-8000-000000000001', 'AC-FACTS', 'c');
insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, status, orchestrator, finished_at)
  values ('eeeeeeee-3333-4000-8000-000000000001', 'aaaaaaaa-3333-4000-8000-000000000001', 'bbbbbbbb-3333-4000-8000-000000000001', 'case_analysis', '1', 'complete', 'n8n', now());
insert into public.analysis_artifacts (owner_user_id, case_id, run_id, kind, key, schema_version, status, payload)
  values ('aaaaaaaa-3333-4000-8000-000000000001', 'bbbbbbbb-3333-4000-8000-000000000001', 'eeeeeeee-3333-4000-8000-000000000001', 'case_report', '-', 'case_report.v3', 'ok', '{"x": 1}');

select set_config('role', 'authenticated', true);
select set_config('request.jwt.claim.sub', 'aaaaaaaa-3333-4000-8000-000000000001', true);
select id, token from public.case_share_create(
  'bbbbbbbb-3333-4000-8000-000000000001', 'eeeeeeee-3333-4000-8000-000000000001', 24, 1
) \gset share_

-- the doctor path, as the system role would call it
reset role;
select is((select count(*)::int from public.case_share_peek(:'share_token')), 1, 'peek resolves a valid token');
select is((select count(*)::int from public.case_share_peek(:'share_token')), 1, 'peeking again still works: it never counts a view (the cap is 1)');
select is((select view_count from public.case_share_links where id = :'share_id'), 0, 'no view was counted');
select is((select count(*)::int from public.case_share_peek('not-a-real-token-at-all')), 0, 'a wrong token peeks to nothing');

select is(public.case_share_fact_set(:'share_token', 'medicine_0123456789', 'medicine', 'Metformin 500 mg', 'confirmed'), true, 'a confirmation is recorded');
select is(public.case_share_fact_set(:'share_token', 'medicine_0123456789', 'medicine', 'Metformin 500 mg', 'corrected', 'Metformin 850 mg'), true, 'a later tap replaces it, with a correction');
select is((select count(*)::int from public.case_share_fact_checks where link_id = :'share_id'), 1, 'one row per fact');
select is((select correction from public.case_share_fact_checks where link_id = :'share_id'), 'Metformin 850 mg', 'the correction is stored beside, not over, the shown label');
select is((select label from public.case_share_fact_checks where link_id = :'share_id'), 'Metformin 500 mg', 'the label the doctor was shown is kept as it was');
select throws_ok(
  $$select public.case_share_fact_set('x', 'medicine_0123456789', 'medicine', 'a', 'corrected', null)$$,
  'CS004', null, 'corrected needs a correction'
);
select throws_ok(
  $$select public.case_share_fact_set('x', 'medicine_0123456789', 'medicine', 'a', 'confirmed', 'something')$$,
  'CS004', null, 'a confirmation carries no correction'
);
select throws_ok(
  $$select public.case_share_fact_set('x', 'medicine_0123456789', 'medicine', 'a', 'maybe')$$,
  'CS003', null, 'an unknown state is refused'
);
select is(public.case_share_fact_set('not-a-real-token-at-all', 'medicine_0123456789', 'medicine', 'a', 'confirmed'), false, 'a wrong token writes nothing');

select is(
  public.case_share_fact_overall(:'share_token', '[{"key":"medicine_0123456789","kind":"medicine","label":"Metformin 500 mg"},{"key":"result_aaaaaaaaaa","kind":"result","label":"HbA1c 7.9 %"}]'::jsonb),
  1, 'looks right overall adds only the unanswered fact'
);
select is((select state from public.case_share_fact_checks where link_id = :'share_id' and fact_key = 'medicine_0123456789'), 'corrected', 'an answer already given is kept');
select is((select state from public.case_share_fact_checks where link_id = :'share_id' and fact_key = 'result_aaaaaaaaaa'), 'confirmed', 'the unanswered fact is confirmed');
select is((select count(*)::int from public.case_share_fact_list(:'share_token')), 2, 'the doctor can read their answers back');

-- the patient reads their own review; another account reads nothing
select set_config('role', 'authenticated', true);
select set_config('request.jwt.claim.sub', 'aaaaaaaa-3333-4000-8000-000000000001', true);
select is((select count(*)::int from public.case_fact_review_for_case('bbbbbbbb-3333-4000-8000-000000000001')), 2, 'the owner reads both facts');
select is((select count(*)::int from public.case_fact_review_for_case('bbbbbbbb-3333-4000-8000-000000000001') where state = 'corrected'), 1, 'one corrected');
select set_config('request.jwt.claim.sub', 'aaaaaaaa-3333-4000-8000-000000000002', true);
select is((select count(*)::int from public.case_fact_review_for_case('bbbbbbbb-3333-4000-8000-000000000001')), 0, 'another account sees nothing');

-- the internal corrections list carries no identity
reset role;
select is(jsonb_array_length(public.admin_list_fact_corrections(10)), 1, 'one correction listed');
select is((public.admin_list_fact_corrections(10) -> 0) ?| array['owner_user_id', 'case_id', 'link_id', 'id'], false, 'and it carries no owner, case or link id');

-- revoking keeps the checks but refuses new ones
select set_config('role', 'authenticated', true);
select set_config('request.jwt.claim.sub', 'aaaaaaaa-3333-4000-8000-000000000001', true);
select is(public.case_share_revoke(:'share_id'::uuid), true, 'the owner revokes');
reset role;
select is(public.case_share_fact_set(:'share_token', 'medicine_0123456789', 'medicine', 'a', 'confirmed'), false, 'a revoked link accepts no more taps');
select is(public.case_share_fact_overall(:'share_token', '[]'::jsonb), -1, 'nor "looks right overall"');
select is((select count(*)::int from public.case_share_fact_checks where link_id = :'share_id'), 2, 'the earlier checks stay');

-- deleting the case removes the checks with the link
delete from public.cases where id = 'bbbbbbbb-3333-4000-8000-000000000001';
select is((select count(*)::int from public.case_share_fact_checks where case_id = 'bbbbbbbb-3333-4000-8000-000000000001'), 0, 'deleting the case deletes its fact checks');

select * from finish();
rollback;
