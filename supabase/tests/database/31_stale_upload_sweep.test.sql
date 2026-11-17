-- The stale-upload sweep: callable only by the system role, and it removes nothing but old unfinished uploads.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

select has_function('public', 'documents_sweep_stale', array['interval', 'integer'], 'the sweep function exists');
select is(has_function_privilege('app_system', 'public.documents_sweep_stale(interval, integer)', 'execute'), true, 'the system role may run it');
select is(has_function_privilege('authenticated', 'public.documents_sweep_stale(interval, integer)', 'execute'), false, 'a signed-in person cannot');
select is(has_function_privilege('anon', 'public.documents_sweep_stale(interval, integer)', 'execute'), false, 'anon cannot');
select is(has_table_privilege('app_system', 'public.documents', 'delete'), false, 'the system role still has no delete on documents');

-- behaviour, as the function owner (the test runs as a superuser)
insert into auth.users (id) values ('aaaaaaaa-0000-4000-8000-000000000001');
insert into public.patients (id, owner_user_id, age_years, sex) values ('dddddddd-0000-4000-8000-000000000001', 'aaaaaaaa-0000-4000-8000-000000000001', 40, 'F');
insert into public.cases (id, owner_user_id, patient_id, code, concern) values ('bbbbbbbb-0000-4000-8000-000000000001', 'aaaaaaaa-0000-4000-8000-000000000001', 'dddddddd-0000-4000-8000-000000000001', 'AC-TEST', 'c');
insert into public.documents (id, owner_user_id, case_id, type, title, status, storage_path, created_at) values
  ('cccccccc-0000-4000-8000-000000000001', 'aaaaaaaa-0000-4000-8000-000000000001', 'bbbbbbbb-0000-4000-8000-000000000001', 'lab', 'old unfinished', 'pending_upload', 'aaaaaaaa-0000-4000-8000-000000000001/bbbbbbbb-0000-4000-8000-000000000001/cccccccc-0000-4000-8000-000000000001', now() - interval '3 hours'),
  ('cccccccc-0000-4000-8000-000000000002', 'aaaaaaaa-0000-4000-8000-000000000001', 'bbbbbbbb-0000-4000-8000-000000000001', 'lab', 'fresh unfinished', 'pending_upload', 'aaaaaaaa-0000-4000-8000-000000000001/bbbbbbbb-0000-4000-8000-000000000001/cccccccc-0000-4000-8000-000000000002', now() - interval '2 minutes'),
  ('cccccccc-0000-4000-8000-000000000003', 'aaaaaaaa-0000-4000-8000-000000000001', 'bbbbbbbb-0000-4000-8000-000000000001', 'lab', 'old but finished', 'ready', 'aaaaaaaa-0000-4000-8000-000000000001/bbbbbbbb-0000-4000-8000-000000000001/cccccccc-0000-4000-8000-000000000003', now() - interval '3 hours');

select is((select count(*)::int from public.documents_sweep_stale(interval '1 hour', 100)), 1, 'only the old unfinished upload is removed');
select is((select count(*)::int from public.documents where id = 'cccccccc-0000-4000-8000-000000000002'), 1, 'a fresh unfinished upload stays');
select is((select count(*)::int from public.documents where id = 'cccccccc-0000-4000-8000-000000000003'), 1, 'a finished document is never removed');
select is((select count(*)::int from public.documents_sweep_stale(interval '0 minutes', 100)), 0, 'even with age 0, nothing younger than 15 minutes goes');

select * from finish();
rollback;
