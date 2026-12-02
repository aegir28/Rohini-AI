-- Run against a local database with migrations applied; everything runs in one transaction that is rolled back.
begin;
create extension if not exists pgtap with schema extensions;
select plan(1);
do $$
declare
  pt uuid; doc uuid; stranger uuid; ad uuid; part uuid; app uuid; appid uuid; pat uuid; cs uuid; run1 uuid; rq1 uuid; rq2 uuid; r record; n integer; today date := public.ist_today();
begin
  insert into auth.users (id, email) values (gen_random_uuid(), 'patient@example.com') returning id into pt;
  insert into auth.users (id, email) values (gen_random_uuid(), 'doctor@example.com') returning id into doc;
  insert into auth.users (id, email) values (gen_random_uuid(), 'stranger@example.com') returning id into stranger;

  -- ── application: apply -> pending -> admin approves -> partner + member, not listed until located and phone verified
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  app := public.clinic_apply('  Dr Rao Clinic ', 'clinic', ' Indore ', '+919800011122', 'MP-12345');
  begin perform public.clinic_apply('Another', 'clinic', 'Indore', '+919800011122', null); raise exception 'second pending must fail';
  exception when others then if sqlerrm !~ 'application_already_pending' then raise; end if; end;
  select * into r from public.clinic_apply_status(); assert r.status = 'pending' and r.label = 'Dr Rao Clinic';
  reset role;
  select count(*) into n from public.admin_partner_application_list() where status = 'pending'; assert n = 1;
  part := public.admin_partner_application_decide(app, true, null);
  assert part is not null, 'approved gives a partner id';
  assert public.admin_partner_application_decide(app, true, null) is null, 'cannot decide twice';
  select * into r from public.partners where id = part;
  assert r.subscription_status = 'trial' and r.trial_ends_at > now() + interval '29 days' and r.code ~ '^[A-Z0-9]{4,24}$', 'trial + code';
  assert r.lat is null and r.phone_verified_at is null, 'no location, phone unverified';
  select count(*) into n from public.partners_nearby(22.7, 75.85, 50, 10) where id = part; assert n = 0, 'not listed yet';
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_my(); assert n = 1, 'applicant is a member';
  select * into r from public.clinic_apply_status(); assert r.status = 'approved';
  reset role;
  assert public.admin_partner_set_location(part, 22.7196, 75.8577);
  assert public.admin_partner_set_phone_verified(part, true);
  select count(*) into n from public.partners_nearby(22.7, 75.85, 50, 10) where id = part; assert n = 1, 'listed once placed and verified';
  raise notice 'APPLICATION FLOW OK';

  -- ── a rejected application creates nothing
  perform set_config('request.jwt.claim.sub', stranger::text, true);
  set local role authenticated;
  appid := public.clinic_apply('Fake Clinic', 'doctor', 'Delhi', '+919811100011', null);
  reset role;
  assert public.admin_partner_application_decide(appid, false, null) is null;
  select count(*) into n from public.partners where label = 'Fake Clinic'; assert n = 0, 'rejected makes no partner';
  raise notice 'REJECT OK';

  -- ── appointments
  select code into r from public.partners where id = part;
  insert into public.patients (owner_user_id, age_years, sex) values (pt, 40, 'F') returning id into pat;
  insert into public.cases (owner_user_id, patient_id, code, concern) values (pt, pat, 'C-9', 'knee') returning id into cs;
  insert into public.workflow_runs (owner_user_id, case_id, definition, definition_version, status) values (pt, cs, 'review', '1', 'complete') returning id into run1;
  insert into public.analysis_artifacts (owner_user_id, case_id, run_id, kind, schema_version, status, payload) values (pt, cs, run1, 'case_report', 'case_report.v3', 'ok', '{"t":1}');

  perform set_config('request.jwt.claim.sub', pt::text, true);
  set local role authenticated;
  begin perform public.appointment_request(r.code, today + 1, 'morning', 'Asha', false); raise exception 'consent must be required';
  exception when others then if sqlerrm !~ 'consent_required' then raise; end if; end;
  begin perform public.appointment_request(r.code, today + 1, 'midnight', 'Asha', true); raise exception 'bad slot';
  exception when others then if sqlerrm !~ 'appointment_invalid_slot' then raise; end if; end;
  begin perform public.appointment_request(r.code, today - 1, 'morning', 'Asha', true); raise exception 'past date';
  exception when others then if sqlerrm !~ 'appointment_invalid_date' then raise; end if; end;
  begin perform public.appointment_request(r.code, today + 31, 'morning', 'Asha', true); raise exception 'too far';
  exception when others then if sqlerrm !~ 'appointment_invalid_date' then raise; end if; end;
  assert public.appointment_request('NOSUCH', today + 1, 'morning', 'Asha', true) is null, 'unknown clinic is null, not an error';
  rq1 := public.appointment_request(r.code, today + 1, 'morning', '  Asha K, ends 1122 ', true, cs, run1);
  assert rq1 is not null;
  begin perform public.appointment_request(r.code, today + 1, 'morning', 'Asha', true); raise exception 'duplicate open request';
  exception when unique_violation then null; end;
  rq2 := public.appointment_request(r.code, today + 2, 'evening', null, true);
  assert rq2 is not null;
  select count(*) into n from public.appointment_my(); assert n = 2;
  reset role;
  select is_new_patient, link_id is not null as has_case into r from public.appointment_requests where id = rq1; assert r.is_new_patient and r.has_case, 'first contact is new, case attached';
  select is_new_patient into r from public.appointment_requests where id = rq2; assert not r.is_new_patient, 'second request is not new';
  raise notice 'REQUEST OK';

  -- ── clinic side: members only
  perform set_config('request.jwt.claim.sub', stranger::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_appointments(part); assert n = 0, 'non-member sees nothing';
  assert public.clinic_appointment_decide(part, rq1, 'confirmed', 'ok') = false, 'non-member cannot decide';
  reset role;
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_appointments(part); assert n = 2;
  select * into r from public.clinic_appointments(part) limit 1; assert r.status = 'requested' and r.preferred_date = today + 1, 'soonest waiting first';
  begin perform public.clinic_appointment_decide(part, rq1, 'maybe', null); raise exception 'bad status';
  exception when others then if sqlerrm !~ 'appointment_invalid_status' then raise; end if; end;
  assert public.clinic_appointment_decide(part, rq1, 'confirmed', '  Come at 10:30  ');
  assert public.clinic_appointment_decide(part, rq1, 'declined', null) = false, 'already answered';
  assert public.clinic_appointment_decide(part, rq2, 'declined', 'Closed that day');
  select count(*) into n from public.clinic_inbox(part); assert n = 1, 'case reached the inbox';
  reset role;
  perform set_config('request.jwt.claim.sub', pt::text, true);
  set local role authenticated;
  select status, reply_note into r from public.appointment_my() where id = rq1; assert r.status = 'confirmed' and r.reply_note = 'Come at 10:30';
  assert public.appointment_cancel(rq1), 'patient can cancel';
  assert public.appointment_cancel(rq2) = false, 'declined cannot be cancelled';
  reset role;
  perform set_config('request.jwt.claim.sub', stranger::text, true);
  set local role authenticated;
  assert public.appointment_cancel(rq1) = false, 'someone else cannot cancel';
  reset role;
  raise notice 'CLINIC DECIDE OK';

  -- ── system lookups and no leak
  select count(*) into n from public.partner_member_ids(part); assert n = 1;
  select * into r from public.appointment_notify_info(rq1); assert r.patient_user_id = pt and r.partner_id = part;
  select count(*) into n from information_schema.routine_privileges
   where routine_name in ('appointment_notify_info', 'partner_member_ids', 'admin_partner_application_decide') and grantee in ('authenticated', 'anon', 'public');
  assert n = 0, 'system functions are not reachable by signed-in users';
  raise notice 'ALL APPOINTMENT ASSERTIONS PASSED';
end $$;

select pass('all assertions in this file passed');
select * from finish();
rollback;
