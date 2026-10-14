-- mark_document_unreadable: the photo reasons set a needs_attention note that names the fix.
-- mark_document_unreadable: the one write the system path has on documents. Active run only, own case only, one
-- status transition (ready -> needs_attention), a fixed note chosen by reason code, no table privilege.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

create schema tests;
create function tests.try_as(as_role text, stmt text) returns text
language plpgsql as $$
begin
  perform set_config('role', as_role, true);
  execute stmt;
  execute 'reset role';
  return 'ok';
exception when others then
  execute 'reset role';
  return 'err:' || sqlstate;
end $$;
do $$ begin execute format('grant app_system, app_backend to %I', current_user); end $$;

insert into auth.users (id, aud, role, email) values
  ('f2f2f2f2-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'g1@advisorai.test'),
  ('f2f2f2f2-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'g2@advisorai.test');
insert into public.patients (id, owner_user_id, age_years, sex) values
  ('f2f2f2f2-1000-4000-8000-000000000001', 'f2f2f2f2-0000-4000-8000-000000000001', 52, 'M'),
  ('f2f2f2f2-1000-4000-8000-000000000002', 'f2f2f2f2-0000-4000-8000-000000000002', 41, 'F');
insert into public.cases (id, owner_user_id, patient_id, code, concern) values
  ('f2f2f2f2-2000-4000-8000-000000000001', 'f2f2f2f2-0000-4000-8000-000000000001', 'f2f2f2f2-1000-4000-8000-000000000001', 'AC-G1', 'synthetic concern one'),
  ('f2f2f2f2-2000-4000-8000-000000000002', 'f2f2f2f2-0000-4000-8000-000000000002', 'f2f2f2f2-1000-4000-8000-000000000002', 'AC-G2', 'synthetic concern two');
insert into public.documents (id, owner_user_id, case_id, type, title, status, storage_path, mime_type, size_bytes, pages) values
  ('f2f2f2f2-4000-4000-8000-000000000001', 'f2f2f2f2-0000-4000-8000-000000000001', 'f2f2f2f2-2000-4000-8000-000000000001', 'lab', 'scan.png', 'ready', 'f2f2f2f2-0000-4000-8000-000000000001/f2f2f2f2-2000-4000-8000-000000000001/f2f2f2f2-4000-4000-8000-000000000001', 'image/png', 1000, 1),
  ('f2f2f2f2-4000-4000-8000-000000000002', 'f2f2f2f2-0000-4000-8000-000000000001', 'f2f2f2f2-2000-4000-8000-000000000001', 'lab', 'scan2.png', 'ready', 'f2f2f2f2-0000-4000-8000-000000000001/f2f2f2f2-2000-4000-8000-000000000001/f2f2f2f2-4000-4000-8000-000000000002', 'image/png', 1000, 1),
  ('f2f2f2f2-4000-4000-8000-000000000003', 'f2f2f2f2-0000-4000-8000-000000000002', 'f2f2f2f2-2000-4000-8000-000000000002', 'lab', 'other.png', 'ready', 'f2f2f2f2-0000-4000-8000-000000000002/f2f2f2f2-2000-4000-8000-000000000002/f2f2f2f2-4000-4000-8000-000000000003', 'image/png', 1000, 1);
insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, orchestrator, idempotency_key, status) values
  ('f2f2f2f2-3000-4000-8000-000000000001', 'f2f2f2f2-0000-4000-8000-000000000001', 'f2f2f2f2-2000-4000-8000-000000000001', 'case_analysis', '1', 'n8n', 'key-g1-000001', 'running');


select ok(public.mark_document_unreadable('f2f2f2f2-3000-4000-8000-000000000001', 'f2f2f2f2-4000-4000-8000-000000000001', 'image_dark'), 'image_dark is accepted');
select is((select note from public.documents where id = 'f2f2f2f2-4000-4000-8000-000000000001'), 'This photo is too dark to read. Please add another one with more light.', 'and the note names the fix');
select is((select status from public.documents where id = 'f2f2f2f2-4000-4000-8000-000000000001'), 'needs_attention', 'status needs_attention');
select throws_ok($$select public.mark_document_unreadable('f2f2f2f2-3000-4000-8000-000000000001', 'f2f2f2f2-4000-4000-8000-000000000002', 'image_nonsense')$$, '22023', 'unknown reason', 'an unknown reason is refused');

select * from finish();
rollback;
