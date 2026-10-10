-- Finer document states: partially_read and failed, set only through mark_document_unreadable, ready -> state only,
-- fixed notes by reason code, and the table constraint knows exactly the seven states.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

insert into auth.users (id, aud, role, email) values
  ('f3f3f3f3-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'f3@advisorai.test');
insert into public.patients (id, owner_user_id, age_years, sex) values
  ('f3f3f3f3-1000-4000-8000-000000000001', 'f3f3f3f3-0000-4000-8000-000000000001', 47, 'F');
insert into public.cases (id, owner_user_id, patient_id, code, concern) values
  ('f3f3f3f3-2000-4000-8000-000000000001', 'f3f3f3f3-0000-4000-8000-000000000001', 'f3f3f3f3-1000-4000-8000-000000000001', 'AC-F3', 'synthetic concern');
insert into public.documents (id, owner_user_id, case_id, type, title, status, storage_path, mime_type, size_bytes, pages) values
  ('f3f3f3f3-4000-4000-8000-000000000001', 'f3f3f3f3-0000-4000-8000-000000000001', 'f3f3f3f3-2000-4000-8000-000000000001', 'lab', 'partly.pdf', 'ready', 'f3f3f3f3-0000-4000-8000-000000000001/f3f3f3f3-2000-4000-8000-000000000001/f3f3f3f3-4000-4000-8000-000000000001', 'application/pdf', 1000, 3),
  ('f3f3f3f3-4000-4000-8000-000000000002', 'f3f3f3f3-0000-4000-8000-000000000001', 'f3f3f3f3-2000-4000-8000-000000000001', 'lab', 'broken.pdf', 'ready', 'f3f3f3f3-0000-4000-8000-000000000001/f3f3f3f3-2000-4000-8000-000000000001/f3f3f3f3-4000-4000-8000-000000000002', 'application/pdf', 1000, 1),
  ('f3f3f3f3-4000-4000-8000-000000000003', 'f3f3f3f3-0000-4000-8000-000000000001', 'f3f3f3f3-2000-4000-8000-000000000001', 'lab', 'blurry.png', 'ready', 'f3f3f3f3-0000-4000-8000-000000000001/f3f3f3f3-2000-4000-8000-000000000001/f3f3f3f3-4000-4000-8000-000000000003', 'image/png', 1000, 1);
insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, orchestrator, idempotency_key, status) values
  ('f3f3f3f3-3000-4000-8000-000000000001', 'f3f3f3f3-0000-4000-8000-000000000001', 'f3f3f3f3-2000-4000-8000-000000000001', 'case_analysis', '1', 'n8n', 'key-f3-000001', 'running');

select is((select public.mark_document_unreadable('f3f3f3f3-3000-4000-8000-000000000001', 'f3f3f3f3-4000-4000-8000-000000000001', 'partial_read', 0.62)), true, 'a partly read document is marked');
select is((select status from public.documents where id = 'f3f3f3f3-4000-4000-8000-000000000001'), 'partially_read', 'its status is partially_read, not needs_attention');
select ok((select note like 'Only some pages%' from public.documents where id = 'f3f3f3f3-4000-4000-8000-000000000001'), 'with a fixed note that says only some pages were read');

select is((select public.mark_document_unreadable('f3f3f3f3-3000-4000-8000-000000000001', 'f3f3f3f3-4000-4000-8000-000000000002', 'ocr_failed')), true, 'a failed read is marked');
select is((select status from public.documents where id = 'f3f3f3f3-4000-4000-8000-000000000002'), 'failed', 'its status is failed');
select ok((select note like 'Reading this document failed%' from public.documents where id = 'f3f3f3f3-4000-4000-8000-000000000002'), 'with its own fixed note');

select is((select public.mark_document_unreadable('f3f3f3f3-3000-4000-8000-000000000001', 'f3f3f3f3-4000-4000-8000-000000000001', 'ocr_empty')), false, 'a document that is no longer ready is not changed again');
select is((select status from public.documents where id = 'f3f3f3f3-4000-4000-8000-000000000001'), 'partially_read', 'so a partly read document stays partly read');

select is((select public.mark_document_unreadable('f3f3f3f3-3000-4000-8000-000000000001', 'f3f3f3f3-4000-4000-8000-000000000003', 'ocr_low_confidence', 0.2)), true, 'an unclear scan is still needs_attention');
select is((select status from public.documents where id = 'f3f3f3f3-4000-4000-8000-000000000003'), 'needs_attention', 'unchanged behaviour for unreadable documents');

select throws_ok($$update public.documents set status = 'bogus' where id = 'f3f3f3f3-4000-4000-8000-000000000003'$$, '23514', null, 'the table accepts only the seven known states');
select lives_ok($$update public.documents set status = 'failed' where id = 'f3f3f3f3-4000-4000-8000-000000000003'$$, 'failed is a known state');

select * from finish();
rollback;
