-- Accuracy tracking and clinical review: tables are closed to every API role; only app_system runs the functions.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

select has_column('public', 'eval_runs', 'suite', 'eval runs say which suite they belong to');
select is(has_table_privilege('authenticated', 'public.registry_reviews', 'select'), false, 'a user cannot read registry reviews');
select is(has_table_privilege('app_system', 'public.registry_reviews', 'select'), false, 'not even the pipeline role reads the table directly');
select is(has_table_privilege('authenticated', 'public.sample_ratings', 'select'), false, 'a user cannot read ratings');
select is((select relrowsecurity and relforcerowsecurity from pg_class where oid = 'public.sample_ratings'::regclass), true, 'row security is forced on ratings');
select is((select relrowsecurity and relforcerowsecurity from pg_class where oid = 'public.registry_reviews'::regclass), true, 'and on reviews');

select is(has_function_privilege('app_system', 'public.admin_set_registry_review(text, text, text, uuid, text)', 'execute'), true, 'app_system may review');
select is(has_function_privilege('authenticated', 'public.admin_set_registry_review(text, text, text, uuid, text)', 'execute'), false, 'a user may not');
select is(has_function_privilege('anon', 'public.admin_accuracy_dashboard(int)', 'execute'), false, 'anon cannot read the dashboard');
select is(has_function_privilege('authenticated', 'public.admin_sample_queue(int)', 'execute'), false, 'a user cannot draw sample reports');

select lives_ok($$select public.admin_set_registry_review('medicines', 'paracetamol', 'approved', gen_random_uuid(), 'checked')$$, 'a medicine can be approved');
select lives_ok($$select public.admin_set_registry_review('medicines', 'paracetamol', 'draft', gen_random_uuid(), null)$$, 'and put back to draft (an upsert)');
select is(jsonb_array_length(public.admin_list_registry_reviews('medicines')), 1, 'one row per item');
select is(public.admin_list_registry_reviews('medicines')->0->>'status', 'draft', 'the latest decision stands');
select throws_ok($$select public.admin_set_registry_review('other', 'x', 'approved', gen_random_uuid(), null)$$, null, null, 'an unknown registry is refused');
select throws_ok($$select public.admin_set_registry_review('medicines', 'x', 'maybe', gen_random_uuid(), null)$$, null, null, 'a status is draft or approved');

select lives_ok($$select public.admin_add_sample_rating(gen_random_uuid(), '00000000-0000-0000-0000-0000000000aa', null, 'minor_error', 'wording')$$, 'a rating can be added');
select is(jsonb_array_length(public.admin_list_sample_ratings(10)), 1, 'and listed');
select throws_ok($$select public.admin_add_sample_rating(gen_random_uuid(), gen_random_uuid(), null, 'terrible', null)$$, null, null, 'a rating is correct, minor_error or major_error');
select ok(public.admin_accuracy_dashboard(30) ?& array['runs', 'ratings'], 'the dashboard has runs and ratings');
select is(jsonb_array_length(public.admin_sample_queue(5)), 0, 'no synthetic report is waiting in an empty database');

select * from finish();
rollback;
