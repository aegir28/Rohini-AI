-- A case records only whether it is for someone else; the pipeline reads that flag and never reads people.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

select has_column('public', 'cases', 'for_someone_else', 'the case records whether it is for someone else');
select is((select column_default from information_schema.columns where table_schema = 'public' and table_name = 'cases' and column_name = 'for_someone_else'), 'false', 'a case starts as for the person themselves');
select is(has_column_privilege('app_system', 'public.cases', 'for_someone_else', 'select'), true, 'the pipeline role may read the flag');
select is(has_column_privilege('app_system', 'public.cases', 'for_someone_else', 'update'), false, 'the pipeline role cannot change it');
select is(has_column_privilege('authenticated', 'public.cases', 'for_someone_else', 'insert'), true, 'a user sets it when creating a case');
select has_trigger('public', 'cases', 'cases_for_someone_else_immutable', 'it cannot change after the case is created');
select is(has_column_privilege('anon', 'public.cases', 'for_someone_else', 'select'), false, 'anon cannot read it');
select is(has_table_privilege('app_system', 'public.people', 'select'), false, 'the pipeline role still cannot read people');
select is(has_column_privilege('app_system', 'public.cases', 'person_id', 'select'), false, 'nor the person link that leads to it');

select * from finish();
rollback;
