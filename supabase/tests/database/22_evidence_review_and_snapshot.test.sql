-- evidence_reviews (append-only, owner-only RLS) and the frozen per-case demographic snapshot.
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
  ('c1c1c1c1-0000-4000-8000-000000000001', 'authenticated', 'authenticated', 'c1@advisorai.test'),
  ('c1c1c1c1-0000-4000-8000-000000000002', 'authenticated', 'authenticated', 'c2@advisorai.test');
insert into public.patients (id, owner_user_id, age_years, age_months, age_group, sex) values
  ('c1c1c1c1-1000-4000-8000-000000000001', 'c1c1c1c1-0000-4000-8000-000000000001', 0, 7, 'infant', 'F'),
  ('c1c1c1c1-1000-4000-8000-000000000002', 'c1c1c1c1-0000-4000-8000-000000000002', 41, null, 'adult', 'M');
insert into public.cases (id, owner_user_id, patient_id, code, concern) values
  ('c1c1c1c1-2000-4000-8000-000000000001', 'c1c1c1c1-0000-4000-8000-000000000001', 'c1c1c1c1-1000-4000-8000-000000000001', 'AC-H1', 'synthetic one'),
  ('c1c1c1c1-2000-4000-8000-000000000002', 'c1c1c1c1-0000-4000-8000-000000000002', 'c1c1c1c1-1000-4000-8000-000000000002', 'AC-H2', 'synthetic two');
insert into public.documents (id, owner_user_id, case_id, type, title, status, storage_path) values
  ('c1c1c1c1-3000-4000-8000-000000000001', 'c1c1c1c1-0000-4000-8000-000000000001', 'c1c1c1c1-2000-4000-8000-000000000001', 'prescription', 'rx.jpg', 'ready',
   'c1c1c1c1-0000-4000-8000-000000000001/c1c1c1c1-2000-4000-8000-000000000001/c1c1c1c1-3000-4000-8000-000000000001'),
  ('c1c1c1c1-3000-4000-8000-000000000002', 'c1c1c1c1-0000-4000-8000-000000000002', 'c1c1c1c1-2000-4000-8000-000000000002', 'prescription', 'rx2.jpg', 'ready',
   'c1c1c1c1-0000-4000-8000-000000000002/c1c1c1c1-2000-4000-8000-000000000002/c1c1c1c1-3000-4000-8000-000000000002');

-- ── the snapshot is frozen ──────────────────────────────────────────────────────────────────────
select is(tests.try_as('c1c1c1c1-0000-4000-8000-000000000001', $$update public.patients set age_years = 9 where id = 'c1c1c1c1-1000-4000-8000-000000000001'$$), 'err:42501', 'age cannot change after the case exists');
select is(tests.try_as('c1c1c1c1-0000-4000-8000-000000000001', $$update public.patients set sex = 'M' where id = 'c1c1c1c1-1000-4000-8000-000000000001'$$), 'err:42501', 'sex cannot change');
select is(tests.try_as('c1c1c1c1-0000-4000-8000-000000000001', $$update public.patients set age_group = 'adult' where id = 'c1c1c1c1-1000-4000-8000-000000000001'$$), 'err:42501', 'age group cannot change');
select is((select age_months::text || age_group from public.patients where id = 'c1c1c1c1-1000-4000-8000-000000000001'), '7infant', 'and the stored snapshot is unchanged');
select throws_ok($$insert into public.patients (owner_user_id, age_years, age_months, sex) values ('c1c1c1c1-0000-4000-8000-000000000001', 1, 12, 'F')$$, '23514', null, 'months are 0 to 11');

-- ── owner can write and read their own trail ────────────────────────────────────────────────────
select is(tests.try_as('c1c1c1c1-0000-4000-8000-000000000001', $$insert into public.evidence_reviews (owner_user_id, case_id, document_id, item_kind, item_id, version, action, contract_version, request_key)
  values ('c1c1c1c1-0000-4000-8000-000000000001', 'c1c1c1c1-2000-4000-8000-000000000001', 'c1c1c1c1-3000-4000-8000-000000000001', 'mark', 'mark_abc', 1, 'confirm', 'prescription-evidence.v1', 'req-aaaaaaaa-1')$$), 'ok:1', 'owner appends a review');
select is(tests.try_as('c1c1c1c1-0000-4000-8000-000000000001', $$select 1 from public.evidence_reviews$$), 'ok:1', 'owner reads it back');
select is(tests.try_as('c1c1c1c1-0000-4000-8000-000000000001', $$insert into public.evidence_reviews (owner_user_id, case_id, document_id, item_kind, item_id, version, action, contract_version, request_key)
  values ('c1c1c1c1-0000-4000-8000-000000000001', 'c1c1c1c1-2000-4000-8000-000000000001', 'c1c1c1c1-3000-4000-8000-000000000001', 'mark', 'mark_abc', 1, 'reject', 'prescription-evidence.v1', 'req-aaaaaaaa-2')$$), 'err:23505', 'a second writer with the same version is refused (optimistic concurrency)');
select is(tests.try_as('c1c1c1c1-0000-4000-8000-000000000001', $$insert into public.evidence_reviews (owner_user_id, case_id, document_id, item_kind, item_id, version, action, contract_version, request_key)
  values ('c1c1c1c1-0000-4000-8000-000000000001', 'c1c1c1c1-2000-4000-8000-000000000001', 'c1c1c1c1-3000-4000-8000-000000000001', 'mark', 'mark_zzz', 1, 'confirm', 'prescription-evidence.v1', 'req-aaaaaaaa-1')$$), 'err:23505', 'the same idempotency key never writes a second row');
select is(tests.try_as('c1c1c1c1-0000-4000-8000-000000000001', $$insert into public.evidence_reviews (owner_user_id, case_id, document_id, item_kind, item_id, version, action, contract_version)
  values ('c1c1c1c1-0000-4000-8000-000000000001', 'c1c1c1c1-2000-4000-8000-000000000001', 'c1c1c1c1-3000-4000-8000-000000000001', 'line', 'span_1', 1, 'correct', 'prescription-evidence.v1')$$), 'err:23514', 'a correction must carry values');

-- ── append-only ─────────────────────────────────────────────────────────────────────────────────
select is(tests.try_as('c1c1c1c1-0000-4000-8000-000000000001', $$update public.evidence_reviews set action = 'reject'$$), 'err:42501', 'no update');
select is(tests.try_as('c1c1c1c1-0000-4000-8000-000000000001', $$delete from public.evidence_reviews$$), 'err:42501', 'no delete');
select throws_ok($$update public.evidence_reviews set note = 'x'$$, '42501', null, 'even the table owner cannot update (trigger)');

-- ── other users and anon ────────────────────────────────────────────────────────────────────────
select is(tests.try_as('c1c1c1c1-0000-4000-8000-000000000002', $$select 1 from public.evidence_reviews$$), 'ok:0', 'another user sees nothing');
select is(tests.try_as('c1c1c1c1-0000-4000-8000-000000000002', $$insert into public.evidence_reviews (owner_user_id, case_id, document_id, item_kind, item_id, version, action, contract_version)
  values ('c1c1c1c1-0000-4000-8000-000000000002', 'c1c1c1c1-2000-4000-8000-000000000001', 'c1c1c1c1-3000-4000-8000-000000000001', 'mark', 'm', 1, 'confirm', 'prescription-evidence.v1')$$), 'err:23503', 'cannot write onto someone else''s case or document');
select is(tests.try_as('c1c1c1c1-0000-4000-8000-000000000002', $$insert into public.evidence_reviews (owner_user_id, case_id, document_id, item_kind, item_id, version, action, contract_version)
  values ('c1c1c1c1-0000-4000-8000-000000000001', 'c1c1c1c1-2000-4000-8000-000000000001', 'c1c1c1c1-3000-4000-8000-000000000001', 'mark', 'm', 1, 'confirm', 'prescription-evidence.v1')$$), 'err:42501', 'cannot write as another owner');
select is(tests.try_as(null, $$select 1 from public.evidence_reviews$$, 'anon'), 'err:42501', 'anon has no access');
select is(tests.try_as(null, $$select 1 from public.evidence_reviews$$, 'app_system'), 'ok:0', 'the system role sees nothing while no run of the case is active');
insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, status) values
  ('c1c1c1c1-5000-4000-8000-000000000001', 'c1c1c1c1-0000-4000-8000-000000000001', 'c1c1c1c1-2000-4000-8000-000000000001', 'case_analysis', '1', 'running');
select is(tests.try_as(null, $$select 1 from public.evidence_reviews$$, 'app_system'), 'ok:1', 'and reads the trail of the case while its run is active');
select is(tests.try_as(null, $$insert into public.evidence_reviews (owner_user_id, case_id, document_id, item_kind, item_id, version, action, contract_version)
  values ('c1c1c1c1-0000-4000-8000-000000000001', 'c1c1c1c1-2000-4000-8000-000000000001', 'c1c1c1c1-3000-4000-8000-000000000001', 'mark', 'zz', 9, 'confirm', 'prescription-evidence.v1')$$, 'app_system'), 'err:42501', 'but can never write it');

select * from finish();
rollback;
