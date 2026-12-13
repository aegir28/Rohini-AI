-- Run against a local database with migrations applied; everything runs in one transaction that is rolled back.
-- The doctor brief's source: only a member, only its own CONFIRMED appointment, only while the patient's link is
-- valid; age, sex and pregnancy from the person, never a name; and opening it counts as opening the case.
begin;
create extension if not exists pgtap with schema extensions;
select plan(1);
do $$
declare
  pt uuid; doc uuid; stranger uuid; part uuid; pat uuid; per uuid; cs uuid; run1 uuid; rq uuid; rq2 uuid; lk uuid;
  r record; n integer; code text; today date := public.ist_today();
begin
  insert into auth.users (id, email) values (gen_random_uuid(), 'brief-patient@example.com') returning id into pt;
  insert into auth.users (id, email) values (gen_random_uuid(), 'brief-doctor@example.com') returning id into doc;
  insert into auth.users (id, email) values (gen_random_uuid(), 'brief-stranger@example.com') returning id into stranger;

  -- A clinic, its member, placed on the map.
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  part := public.clinic_apply('Brief Test Clinic', 'clinic', 'Indore', '+919800099911', 'MP-777');
  reset role;
  part := public.admin_partner_application_decide(part, true, null);
  select p.code into code from public.partners p where p.id = part;

  -- The patient's finished case, for a person with an age, a sex and a pregnancy status.
  insert into public.patients (owner_user_id, age_years, sex) values (pt, 30, 'F') returning id into pat;
  delete from public.people where owner_user_id = pt;
  insert into public.people (owner_user_id, display_name, relation, sex, age_years, pregnancy_status)
    values (pt, 'Me', 'self', 'F', 31, 'pregnant') returning id into per;
  insert into public.cases (owner_user_id, patient_id, person_id, code, concern)
    values (pt, pat, per, 'C-BRIEF', 'bleeding') returning id into cs;
  insert into public.workflow_runs (owner_user_id, case_id, definition, definition_version, status)
    values (pt, cs, 'review', '1', 'complete') returning id into run1;
  insert into public.analysis_artifacts (owner_user_id, case_id, run_id, kind, schema_version, status, payload)
    values (pt, cs, run1, 'case_report', 'case_report.v3', 'ok', '{"doctor_view": {"symptoms": []}}');

  perform set_config('request.jwt.claim.sub', pt::text, true);
  set local role authenticated;
  rq := public.appointment_request(code, today + 1, 'morning', 'A K', true, cs, run1);
  rq2 := public.appointment_request(code, today + 2, 'evening', null, true, null, null);
  reset role;
  select link_id into lk from public.appointment_requests where id = rq;
  assert lk is not null, 'the case is attached';

  -- Before the clinic answers: nothing, even for a member.
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_appointment_brief_source(part, rq); assert n = 0, 'not before confirming';
  assert public.clinic_appointment_decide(part, rq, 'confirmed', 'Come at 10');
  select * into r from public.clinic_appointment_brief_source(part, rq);
  assert r.case_report ? 'doctor_view', 'the frozen report';
  assert r.age_years = 31 and r.sex = 'F' and r.pregnant, 'age, sex and pregnancy from the person';
  assert r.preferred_date = today + 1 and r.slot = 'morning', 'the visit';
  -- A confirmed appointment that carries no case has no brief.
  assert public.clinic_appointment_decide(part, rq2, 'confirmed', null);
  select count(*) into n from public.clinic_appointment_brief_source(part, rq2); assert n = 0, 'no case, no brief';
  reset role;
  select view_count into n from public.case_share_links where id = lk; assert n = 1, 'opening the brief counts as opening';

  -- Nobody else: not a stranger, not the patient, not with another clinic's id.
  perform set_config('request.jwt.claim.sub', stranger::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_appointment_brief_source(part, rq); assert n = 0, 'stranger sees nothing';
  reset role;
  perform set_config('request.jwt.claim.sub', pt::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_appointment_brief_source(part, rq); assert n = 0, 'patient is not a member';
  reset role;
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_appointment_brief_source(gen_random_uuid(), rq); assert n = 0, 'wrong clinic';
  reset role;

  -- The patient takes the case back: the brief goes with it.
  update public.case_share_links set revoked_at = now() where id = lk;
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_appointment_brief_source(part, rq); assert n = 0, 'revoked link, no brief';
  reset role;

  -- Cancelling takes the case back: a fresh request with the case, confirmed, then cancelled by the patient.
  update public.case_share_links set revoked_at = null where id = lk;
  perform set_config('request.jwt.claim.sub', pt::text, true);
  set local role authenticated;
  assert public.appointment_cancel(rq), 'patient cancels';
  assert not public.appointment_cancel(rq), 'only once';
  reset role;
  select count(*) into n from public.case_share_links where id = lk and revoked_at is not null;
  assert n = 1, 'cancelling revokes the shared case';
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_appointment_brief_source(part, rq); assert n = 0, 'cancelled, no brief';
  reset role;
  -- A cancel with no case attached touches no link.
  perform set_config('request.jwt.claim.sub', pt::text, true);
  set local role authenticated;
  assert public.appointment_cancel(rq2);
  reset role;

  -- The function is not callable by anon.
  assert not has_function_privilege('anon', 'public.clinic_appointment_brief_source(uuid, uuid)', 'execute');
  raise notice 'DOCTOR BRIEF OK';
end $$;
select pass('doctor brief source is gated to confirmed appointments of members with a valid link');
select * from finish();
rollback;
