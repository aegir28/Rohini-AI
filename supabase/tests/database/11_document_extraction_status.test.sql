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
  ('f1f1f1f1-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'f1@advisorai.test'),
  ('f1f1f1f1-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'f2@advisorai.test');
insert into public.patients (id, owner_user_id, age_years, sex) values
  ('f1f1f1f1-1000-4000-8000-000000000001', 'f1f1f1f1-0000-4000-8000-000000000001', 52, 'M'),
  ('f1f1f1f1-1000-4000-8000-000000000002', 'f1f1f1f1-0000-4000-8000-000000000002', 41, 'F');
insert into public.cases (id, owner_user_id, patient_id, code, concern) values
  ('f1f1f1f1-2000-4000-8000-000000000001', 'f1f1f1f1-0000-4000-8000-000000000001', 'f1f1f1f1-1000-4000-8000-000000000001', 'AC-F1', 'synthetic concern one'),
  ('f1f1f1f1-2000-4000-8000-000000000002', 'f1f1f1f1-0000-4000-8000-000000000002', 'f1f1f1f1-1000-4000-8000-000000000002', 'AC-F2', 'synthetic concern two');
insert into public.documents (id, owner_user_id, case_id, type, title, status, storage_path, mime_type, size_bytes, pages) values
  ('f1f1f1f1-4000-4000-8000-000000000001', 'f1f1f1f1-0000-4000-8000-000000000001', 'f1f1f1f1-2000-4000-8000-000000000001', 'lab', 'scan.png', 'ready', 'f1f1f1f1-0000-4000-8000-000000000001/f1f1f1f1-2000-4000-8000-000000000001/f1f1f1f1-4000-4000-8000-000000000001', 'image/png', 1000, 1),
  ('f1f1f1f1-4000-4000-8000-000000000002', 'f1f1f1f1-0000-4000-8000-000000000001', 'f1f1f1f1-2000-4000-8000-000000000001', 'lab', 'scan2.png', 'ready', 'f1f1f1f1-0000-4000-8000-000000000001/f1f1f1f1-2000-4000-8000-000000000001/f1f1f1f1-4000-4000-8000-000000000002', 'image/png', 1000, 1),
  ('f1f1f1f1-4000-4000-8000-000000000003', 'f1f1f1f1-0000-4000-8000-000000000002', 'f1f1f1f1-2000-4000-8000-000000000002', 'lab', 'other.png', 'ready', 'f1f1f1f1-0000-4000-8000-000000000002/f1f1f1f1-2000-4000-8000-000000000002/f1f1f1f1-4000-4000-8000-000000000003', 'image/png', 1000, 1);
insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, orchestrator, idempotency_key, status) values
  ('f1f1f1f1-3000-4000-8000-000000000001', 'f1f1f1f1-0000-4000-8000-000000000001', 'f1f1f1f1-2000-4000-8000-000000000001', 'case_analysis', '1', 'n8n', 'key-f1-000001', 'running');

select is(tests.try_as('authenticated', $$select public.mark_document_unreadable('f1f1f1f1-3000-4000-8000-000000000001', 'f1f1f1f1-4000-4000-8000-000000000001', 'ocr_empty')$$), 'err:42501', 'authenticated cannot call it');
select is(tests.try_as('anon', $$select public.mark_document_unreadable('f1f1f1f1-3000-4000-8000-000000000001', 'f1f1f1f1-4000-4000-8000-000000000001', 'ocr_empty')$$), 'err:42501', 'anon cannot call it');
select is(tests.try_as('app_system', $$update public.documents set status = 'needs_attention'$$), 'err:42501', 'app_system has no table UPDATE on documents');

select is((select public.mark_document_unreadable('f1f1f1f1-3000-4000-8000-000000000001', 'f1f1f1f1-4000-4000-8000-000000000001', 'ocr_low_confidence', 0.31)), true, 'an active run marks its own case''s document');
select is((select status from public.documents where id = 'f1f1f1f1-4000-4000-8000-000000000001'), 'needs_attention', 'the document needs attention');
select ok((select note like '%too unclear%' from public.documents where id = 'f1f1f1f1-4000-4000-8000-000000000001'), 'with a fixed, person-safe note');
select is((select ocr_confidence from public.documents where id = 'f1f1f1f1-4000-4000-8000-000000000001'), 0.310, 'and the measured confidence');
select is((select public.mark_document_unreadable('f1f1f1f1-3000-4000-8000-000000000001', 'f1f1f1f1-4000-4000-8000-000000000001', 'ocr_empty')), false, 'it only moves a ready document (second call changes nothing)');
select is((select public.mark_document_unreadable('f1f1f1f1-3000-4000-8000-000000000001', 'f1f1f1f1-4000-4000-8000-000000000003', 'ocr_empty')), false, 'another owner''s document is untouched');
select is((select status from public.documents where id = 'f1f1f1f1-4000-4000-8000-000000000003'), 'ready', 'and stays ready');
select throws_ok($$select public.mark_document_unreadable('f1f1f1f1-3000-4000-8000-000000000001', 'f1f1f1f1-4000-4000-8000-000000000002', 'free text from a caller')$$, '22023', null, 'a reason outside the fixed set is refused (no free text)');
select is((select ocr_confidence is null from public.documents where id = 'f1f1f1f1-4000-4000-8000-000000000002'), true, 'a refused call changed nothing');

update public.workflow_runs set status = 'failed', failure = '{"code":"x"}'::jsonb, finished_at = now() where id = 'f1f1f1f1-3000-4000-8000-000000000001';
select is((select public.mark_document_unreadable('f1f1f1f1-3000-4000-8000-000000000001', 'f1f1f1f1-4000-4000-8000-000000000002', 'ocr_empty')), false, 'a finished run changes nothing');
select is((select status from public.documents where id = 'f1f1f1f1-4000-4000-8000-000000000002'), 'ready', 'the document stays ready');

select * from finish();
rollback;
