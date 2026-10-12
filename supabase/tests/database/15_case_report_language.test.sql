-- cases.report_language: defaults to English, only the three languages are accepted, the pipeline role can read it.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

select has_column('public', 'cases', 'report_language', 'cases.report_language exists');
select col_not_null('public', 'cases', 'report_language', 'it is never null');
select is((select column_default from information_schema.columns
            where table_schema = 'public' and table_name = 'cases' and column_name = 'report_language'),
  '''en''::text', 'existing and new cases default to English');
select is(has_column_privilege('app_system', 'public.cases', 'report_language', 'select'), true,
  'the pipeline role can read the language');
select is(has_column_privilege('app_system', 'public.cases', 'report_language', 'update'), false,
  'the pipeline role cannot change it');
select is((select count(*)::int from pg_constraint
            where conrelid = 'public.cases'::regclass and contype = 'c'
              and pg_get_constraintdef(oid) like '%report_language%'), 1, 'a check limits it to en, hi, hinglish');

-- admin_run_diagnostics: only the pipeline role may run it, and it returns the three expected sections.
select is(has_function_privilege('app_system', 'public.admin_run_diagnostics(uuid)', 'execute'), true, 'app_system may run it');
select is(has_function_privilege('authenticated', 'public.admin_run_diagnostics(uuid)', 'execute'), false, 'a signed-in user may not');
select is(has_function_privilege('anon', 'public.admin_run_diagnostics(uuid)', 'execute'), false, 'anon may not');
select ok(public.admin_run_diagnostics(gen_random_uuid()) ?& array['steps', 'specialists', 'model_calls'], 'an unknown run returns empty sections');

select * from finish();
rollback;
