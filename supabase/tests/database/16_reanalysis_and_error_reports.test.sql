-- Re-analysis columns and the administrator's error tools: only the pipeline role may use them.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

select has_column('public', 'workflow_runs', 'reanalysis_mode', 'the run records quick or full re-analysis');
select has_column('public', 'workflow_runs', 'user_note', 'the run keeps the note the person added');
select is((select count(*)::int from pg_constraint where conrelid = 'public.workflow_runs'::regclass and contype = 'c'
            and pg_get_constraintdef(oid) like '%reanalysis_mode%'), 1, 'only quick or full are accepted');
select is((select count(*)::int from pg_constraint where conrelid = 'public.workflow_runs'::regclass and contype = 'c'
            and pg_get_constraintdef(oid) like '%char_length(user_note)%'), 1, 'the note is limited to 1000 characters');

select is(has_table_privilege('authenticated', 'public.error_reports', 'select'), false, 'a signed-in user cannot read error reports');
select is(has_table_privilege('anon', 'public.error_reports', 'select'), false, 'anon cannot');
select is(has_table_privilege('app_system', 'public.error_reports', 'select'), false, 'not even the pipeline role reads the table directly');
select is((select relrowsecurity and relforcerowsecurity from pg_class where oid = 'public.error_reports'::regclass), true, 'row security is forced');

select is(has_function_privilege('app_system', 'public.admin_add_error_report(uuid, uuid, uuid, text, text, text)', 'execute'), true, 'app_system may add');
select is(has_function_privilege('authenticated', 'public.admin_add_error_report(uuid, uuid, uuid, text, text, text)', 'execute'), false, 'a user may not');
select is(has_function_privilege('authenticated', 'public.admin_error_stats(int)', 'execute'), false, 'a user cannot read the statistics');
select is(has_function_privilege('anon', 'public.admin_list_error_reports(int)', 'execute'), false, 'anon cannot list');

select lives_ok($$select public.admin_add_error_report(gen_random_uuid(), null, null, 'questions', 'asks_doctor_to_review_a_document', 'a note')$$, 'a report can be added');
select is(jsonb_array_length(public.admin_list_error_reports(10)), 1, 'and listed');
select ok(public.admin_error_stats(30) ?& array['auto_corrected', 'reported'], 'the statistics have both parts');
select is((public.admin_error_stats(30)->'reported'->0->>'code'), 'asks_doctor_to_review_a_document', 'the report is counted by its mistake type');
select throws_ok($$select public.admin_add_error_report(gen_random_uuid(), null, null, null, 'Bad Code!', null)$$, null, null, 'a mistake type must be a plain code');

select * from finish();
rollback;
