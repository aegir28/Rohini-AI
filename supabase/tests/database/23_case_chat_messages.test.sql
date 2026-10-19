-- case_chat_messages: owner-only RLS, append-only, shape constraints, cascade with the case.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

create schema tests;
create function tests.try_as(uid uuid, stmt text, as_role text default 'authenticated') returns text
language plpgsql as $$
declare n bigint;
begin
  perform set_config('role', as_role, true);
  perform set_config('request.jwt.claims',
                     case when uid is null then '' else json_build_object('sub', uid, 'role', as_role)::text end, true);
  perform set_config('request.jwt.claim.sub', coalesce(uid::text, ''), true);
  execute stmt;
  get diagnostics n = row_count;
  execute 'reset role';
  return 'ok:' || n;
exception when others then
  execute 'reset role';
  return 'err:' || sqlstate;
end $$;
do $$ begin execute format('grant app_system, app_backend to %I', current_user); end $$;

insert into auth.users (id, aud, role, email) values
  ('c2c2c2c2-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'k1@advisorai.test'),
  ('c2c2c2c2-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'k2@advisorai.test');
insert into public.patients (id, owner_user_id, age_years, sex) values
  ('c2c2c2c2-1000-4000-8000-000000000001', 'c2c2c2c2-0000-4000-8000-000000000001', 30, 'F'),
  ('c2c2c2c2-1000-4000-8000-000000000002', 'c2c2c2c2-0000-4000-8000-000000000002', 41, 'M');
insert into public.cases (id, owner_user_id, patient_id, code, concern) values
  ('c2c2c2c2-2000-4000-8000-000000000001', 'c2c2c2c2-0000-4000-8000-000000000001', 'c2c2c2c2-1000-4000-8000-000000000001', 'CH-A1', 'synthetic one'),
  ('c2c2c2c2-2000-4000-8000-000000000002', 'c2c2c2c2-0000-4000-8000-000000000002', 'c2c2c2c2-1000-4000-8000-000000000002', 'CH-A2', 'synthetic two');

-- ── the owner appends a question and an answer, and reads them back ─────────────────────────────
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000001', $$insert into public.case_chat_messages (owner_user_id, case_id, role, kind, content, counted, request_key)
  values ('c2c2c2c2-0000-4000-8000-000000000001', 'c2c2c2c2-2000-4000-8000-000000000001', 'user', 'question', 'What does my report say about the fever?', true, 'chat-key-0001')$$), 'ok:1', 'owner appends a question');
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000001', $$insert into public.case_chat_messages (owner_user_id, case_id, role, kind, content, section, sources)
  values ('c2c2c2c2-0000-4000-8000-000000000001', 'c2c2c2c2-2000-4000-8000-000000000001', 'assistant', 'answer', 'Your report notes a fever for 3 days.', 'symptoms', '[{"id":"kb.inf-dengue","title":"Dengue (draft)"}]')$$), 'ok:1', 'owner appends an answer with its sources');
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000001', $$select 1 from public.case_chat_messages$$), 'ok:2', 'owner reads both back');

-- ── another person sees nothing and cannot write into this case ─────────────────────────────────
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000002', $$select 1 from public.case_chat_messages$$), 'ok:0', 'another person reads nothing');
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000002', $$insert into public.case_chat_messages (owner_user_id, case_id, role, kind, content)
  values ('c2c2c2c2-0000-4000-8000-000000000002', 'c2c2c2c2-2000-4000-8000-000000000001', 'user', 'question', 'into someone else''s case')$$), 'err:23503', 'a message cannot point at another person''s case (composite foreign key)');
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000002', $$insert into public.case_chat_messages (owner_user_id, case_id, role, kind, content)
  values ('c2c2c2c2-0000-4000-8000-000000000001', 'c2c2c2c2-2000-4000-8000-000000000001', 'user', 'question', 'as someone else')$$), 'err:42501', 'a person cannot write as someone else (RLS)');
select is(tests.try_as(null, $$select 1 from public.case_chat_messages$$, 'anon'), 'err:42501', 'anon has no access');
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000001', $$select 1 from public.case_chat_messages$$, 'app_system'), 'err:42501', 'the system role has no access either');

-- ── append-only ─────────────────────────────────────────────────────────────────────────────────
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000001', $$update public.case_chat_messages set content = 'edited'$$), 'err:42501', 'no update');
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000001', $$delete from public.case_chat_messages$$), 'err:42501', 'no delete');
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000001', $$truncate public.case_chat_messages$$), 'err:42501', 'no truncate');

-- ── shape constraints ───────────────────────────────────────────────────────────────────────────
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000001', $$insert into public.case_chat_messages (owner_user_id, case_id, role, kind, content)
  values ('c2c2c2c2-0000-4000-8000-000000000001', 'c2c2c2c2-2000-4000-8000-000000000001', 'assistant', 'question', 'a question from the assistant')$$), 'err:23514', 'a question is always the person''s');
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000001', $$insert into public.case_chat_messages (owner_user_id, case_id, role, kind, content, counted)
  values ('c2c2c2c2-0000-4000-8000-000000000001', 'c2c2c2c2-2000-4000-8000-000000000001', 'assistant', 'answer', 'counted answer', true)$$), 'err:23514', 'only a person''s question can be counted');
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000001', $$insert into public.case_chat_messages (owner_user_id, case_id, role, kind, content)
  values ('c2c2c2c2-0000-4000-8000-000000000001', 'c2c2c2c2-2000-4000-8000-000000000001', 'assistant', 'answer', '')$$), 'err:23514', 'empty text is refused');
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000001', $$insert into public.case_chat_messages (owner_user_id, case_id, role, kind, content)
  values ('c2c2c2c2-0000-4000-8000-000000000001', 'c2c2c2c2-2000-4000-8000-000000000001', 'assistant', 'answer', repeat('x', 2001))$$), 'err:23514', 'text over 2000 characters is refused');
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000001', $$insert into public.case_chat_messages (owner_user_id, case_id, role, kind, content, language)
  values ('c2c2c2c2-0000-4000-8000-000000000001', 'c2c2c2c2-2000-4000-8000-000000000001', 'assistant', 'answer', 'ok', 'fr')$$), 'err:23514', 'only en, hi or hinglish');
select is(tests.try_as('c2c2c2c2-0000-4000-8000-000000000001', $$insert into public.case_chat_messages (owner_user_id, case_id, role, kind, content, request_key)
  values ('c2c2c2c2-0000-4000-8000-000000000001', 'c2c2c2c2-2000-4000-8000-000000000001', 'user', 'question', 'same key again', 'chat-key-0001')$$), 'err:23505', 'the same idempotency key never writes a second question');

-- ── the messages go with their case ─────────────────────────────────────────────────────────────
delete from public.cases where id = 'c2c2c2c2-2000-4000-8000-000000000001';
select is((select count(*)::int from public.case_chat_messages where case_id = 'c2c2c2c2-2000-4000-8000-000000000001'), 0, 'deleting the case removes its chat history');

select * from finish();
rollback;
