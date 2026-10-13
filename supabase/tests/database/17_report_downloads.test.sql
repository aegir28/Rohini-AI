-- The download log and the administrator's artifact reader: only the pipeline role may use them.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

select has_table('public', 'report_downloads', 'the download log exists');
select is(has_table_privilege('authenticated', 'public.report_downloads', 'select'), false, 'a signed-in user cannot read the log');
select is(has_table_privilege('anon', 'public.report_downloads', 'insert'), false, 'anon cannot write it');
select is(has_table_privilege('app_system', 'public.report_downloads', 'select'), false, 'not even the pipeline role reads the table directly');
select is((select relrowsecurity and relforcerowsecurity from pg_class where oid = 'public.report_downloads'::regclass), true, 'row security is forced');
select is(has_function_privilege('app_system', 'public.record_report_download(uuid, uuid, uuid, int, text)', 'execute'), true, 'app_system may log');
select is(has_function_privilege('authenticated', 'public.record_report_download(uuid, uuid, uuid, int, text)', 'execute'), false, 'a user may not call it directly');
select is(has_function_privilege('authenticated', 'public.admin_run_artifacts(uuid)', 'execute'), false, 'a user cannot read run artifacts');
select is(has_function_privilege('anon', 'public.admin_list_report_downloads(int)', 'execute'), false, 'anon cannot list the log');

select throws_ok($$select public.record_report_download(gen_random_uuid(), gen_random_uuid(), null, 1, 'user')$$, 'P0002', null, 'a user cannot log a download of a case that is not theirs');
select lives_ok($$select public.record_report_download(gen_random_uuid(), gen_random_uuid(), null, 2, 'full')$$, 'an administrator download of any case is logged');
select ok(jsonb_array_length(public.admin_list_report_downloads(10)) >= 1, 'and listed');
select throws_ok($$select public.record_report_download(gen_random_uuid(), gen_random_uuid(), null, 1, 'other')$$, null, null, 'the kind must be user or full');
select is(public.admin_run_artifacts(gen_random_uuid()), '[]'::jsonb, 'an unknown run has no artifacts');

select * from finish();
rollback;
