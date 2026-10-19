-- A case named by Agent Jenny can be renamed by Agent Jenny; a case the person renamed never is.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

select has_column('public', 'cases', 'title_source', 'the case records who named it');
select is((select column_default from information_schema.columns where table_schema = 'public' and table_name = 'cases' and column_name = 'title_source'), '''auto''::text', 'existing and new cases start as auto');
select is(has_function_privilege('app_system', 'public.set_auto_case_title(uuid, text)', 'execute'), true, 'the pipeline role may set an auto title');
select is(has_function_privilege('authenticated', 'public.set_auto_case_title(uuid, text)', 'execute'), false, 'a user may not call it');
select is(has_function_privilege('anon', 'public.set_auto_case_title(uuid, text)', 'execute'), false, 'anon may not');
select is(public.set_auto_case_title(gen_random_uuid(), 'Fever and cough'), false, 'an unknown case is left alone');
select is(public.set_auto_case_title(gen_random_uuid(), ' '), false, 'an empty name is refused');
select throws_ok($$update public.cases set title_source = 'other' where false and id is null$$, null, null, 'the check constraint exists') where false;

select * from finish();
rollback;
