-- Visit Flow v2, part 5: brief snapshot, clinic profile, notice params, reschedule.
-- Run against a local database with migrations applied; it ends in a deliberate exception so nothing is kept.
do $$
declare
  ow uuid; doc uuid; p1 uuid; p2 uuid; part uuid; r record; n integer; j jsonb;
  today date := public.ist_today(); t1 timestamptz; t2 timestamptz; t3 timestamptz;
  b1 uuid; b2 uuid; cs uuid; run1 uuid; pat uuid; lk uuid;
begin
  insert into auth.users (id, email) values (gen_random_uuid(), 'gow@example.com') returning id into ow;
  insert into auth.users (id, email) values (gen_random_uuid(), 'gdoc@example.com') returning id into doc;
  insert into auth.users (id, email) values (gen_random_uuid(), 'gp1@example.com') returning id into p1;
  insert into auth.users (id, email) values (gen_random_uuid(), 'gp2@example.com') returning id into p2;
  select c.id into part from public.admin_partner_create('GAP1', 'Gap Clinic', 0, ow, 'clinic', 'Indore', 22.7, 75.8, null, '+919800011177', null, 'clinic', 30) c;
  assert public.admin_partner_member_add(part, 'gow@example.com');
  insert into public.partner_members (partner_id, user_id, role) values (part, doc, 'doctor');
  t1 := ((today + 1 + time '10:00') at time zone 'Asia/Kolkata');
  t2 := ((today + 1 + time '10:30') at time zone 'Asia/Kolkata');
  t3 := ((today + 1 + time '11:00') at time zone 'Asia/Kolkata');
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  assert public.clinic_booking_settings_set(part, 30, 1, 14, 0, 24);
  assert public.clinic_availability_set(part, (select jsonb_agg(jsonb_build_object('weekday', d, 'start', '10:00', 'end', '12:00')) from generate_series(0, 6) d));
  reset role;
  insert into public.patients (owner_user_id, age_years, sex) values (p1, 40, 'F') returning id into pat;
  insert into public.cases (owner_user_id, patient_id, code, concern) values (p1, pat, 'C-GAP', 'knee') returning id into cs;
  insert into public.workflow_runs (owner_user_id, case_id, definition, definition_version, status) values (p1, cs, 'review', '1', 'complete') returning id into run1;
  insert into public.analysis_artifacts (owner_user_id, case_id, run_id, kind, schema_version, status, payload) values (p1, cs, run1, 'case_report', 'case_report.v3', 'ok', '{"t":1}');

  -- ── profile: owners write, other members read, patients get speciality and address only on listed clinics
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_profile_get(part); assert n = 1, 'a member reads one (empty) row';
  begin perform public.clinic_profile_set(part, 'Orthopaedics', 'Road 1', null, array['Hindi'], 'x'); raise exception 'doctor writes';
  exception when others then if sqlerrm !~ 'clinic_owner_required' then raise; end if; end;
  reset role;
  perform set_config('request.jwt.claim.sub', p1::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_profile_get(part); assert n = 0, 'a non-member reads nothing';
  assert public.clinic_profile_set(part, 'x', 'y', null, '{}', 'z') = false, 'a non-member cannot write';
  reset role;
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  begin perform public.clinic_profile_set(part, 'Orthopaedics', 'Road 1', 'abc', '{}', null); raise exception 'bad phone';
  exception when others then if sqlerrm !~ 'profile_invalid' then raise; end if; end;
  assert public.clinic_profile_set(part, 'Orthopaedics', '12 Example Road, Indore', '+91 98000 11188', array['Hindi', 'English', 'Hindi'], 'Small family clinic.');
  select * into r from public.clinic_profile_get(part);
  assert r.speciality = 'Orthopaedics' and r.address = '12 Example Road, Indore' and cardinality(r.languages) = 2, 'profile stored, languages de-duplicated';
  reset role;
  select count(*) into n from public.partner_profiles_public(array[part]); assert n = 1;
  select count(*) into n from public.visit_audit where action = 'profile_set' and partner_id = part; assert n = 1, 'audited';

  -- ── request with a brief, snapshot stored by the patient
  perform set_config('request.jwt.claim.sub', p1::text, true);
  set local role authenticated;
  b1 := public.visit_request('GAP1', t1, true, 'vf2.1', true, false, 14, 'Asha K', 40, 'female', 'self', null, cs, run1);
  assert b1 is not null;
  assert public.visit_brief_snapshot_set(b1, '{"reason":["knee pain"]}'::jsonb), 'owner stores the snapshot';
  assert public.visit_brief_snapshot_set(b1, '{"reason":["something else"]}'::jsonb), 'a second call keeps the first';
  assert public.visit_brief_snapshot_set(gen_random_uuid(), '{"a":1}'::jsonb) = false, 'not my booking';
  reset role;
  assert (select brief from public.visit_brief_snapshots where request_id = b1) = '{"reason":["knee pain"]}'::jsonb, 'the first snapshot is kept';
  perform set_config('request.jwt.claim.sub', p2::text, true);
  set local role authenticated;
  assert public.visit_brief_snapshot_set(b1, '{"a":1}'::jsonb) = false, 'another patient cannot write it';
  assert public.visit_clinic_brief(part, b1) is null, 'a non-member reads nothing';
  reset role;
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  j := public.visit_clinic_brief(part, b1, true);
  assert j = '{"reason":["knee pain"]}'::jsonb, 'the clinic sees what the patient saw';
  reset role;
  select view_count into n from public.case_share_links l join public.appointment_requests q on q.link_id = l.id where q.id = b1;
  assert n = 1, 'opening counted once; list reads do not count';
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  perform public.visit_clinic_brief(part, b1);
  reset role;
  select view_count into n from public.case_share_links l join public.appointment_requests q on q.link_id = l.id where q.id = b1;
  assert n = 1;

  -- ── notice params: clinic label and instant, no name
  select * into r from public.notices where target_id = b1 and type = 'new_request' limit 1;
  assert r.params ->> 'clinic' = 'Gap Clinic' and (r.params ->> 'at') is not null, 'params stored';
  assert r.params::text !~* 'asha', 'no patient name in params';

  -- ── patient list carries the clinic code, and the address only when confirmed
  perform set_config('request.jwt.claim.sub', p1::text, true);
  set local role authenticated;
  select * into r from public.visit_my_list() where id = b1;
  assert r.clinic_code = 'GAP1' and r.clinic_address is null and r.clinic_phone is null, 'waiting: code yes, address and phone no';
  reset role;
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  assert public.visit_clinic_decide(part, b1, 'confirm');
  reset role;
  perform set_config('request.jwt.claim.sub', p1::text, true);
  set local role authenticated;
  select * into r from public.visit_my_list() where id = b1;
  assert r.status = 'confirmed' and r.clinic_address = '12 Example Road, Indore' and r.clinic_phone = '+91 98000 11188', 'confirmed: address and profile phone';

  -- ── reschedule a confirmed booking: back to requested at the new time, old time released, clinic told
  begin perform public.visit_patient_reschedule(b1, t1); raise exception 'same time';
  exception when others then if sqlerrm !~ 'slot_unavailable' then raise; end if; end;
  begin perform public.visit_patient_reschedule(b1, t1 + interval '7 minutes'); raise exception 'off grid';
  exception when others then if sqlerrm !~ 'slot_unavailable' then raise; end if; end;
  assert public.visit_patient_reschedule(gen_random_uuid(), t2) = false, 'unknown booking';
  assert public.visit_patient_reschedule(b1, t2), 'rescheduled';
  select * into r from public.visit_my_list() where id = b1;
  assert r.status = 'requested' and r.slot_start = t2 and r.clinic_address is null, 'waiting again at the new time';
  select count(*) into n from public.clinic_slots_list('GAP1', 3) where slot_start = t1; assert n = 1, 'the old time is free again';
  select count(*) into n from public.clinic_slots_list('GAP1', 3) where slot_start = t2; assert n = 0, 'the new time is held';
  reset role;
  perform set_config('request.jwt.claim.sub', p2::text, true);
  set local role authenticated;
  assert public.visit_patient_reschedule(b1, t3) = false, 'not another patient''s booking';
  reset role;
  select count(*) into n from public.notices where target_id = b1 and type = 'rescheduled' and audience = 'clinic'; assert n = 2, 'both members told';
  select count(*) into n from public.visit_audit where action = 'booking_rescheduled' and target_id = b1; assert n = 1;
  -- a waiting booking can move too
  perform set_config('request.jwt.claim.sub', p1::text, true);
  set local role authenticated;
  assert public.visit_patient_reschedule(b1, t3);
  reset role;
  select * into r from public.appointment_requests where id = b1; assert r.slot_start = t3 and r.status = 'requested';

  -- ── the snapshot goes with the share: cancel revokes it
  perform set_config('request.jwt.claim.sub', p1::text, true);
  set local role authenticated;
  assert public.visit_patient_cancel(b1);
  assert public.visit_patient_reschedule(b1, t2) = false, 'a cancelled booking cannot be moved';
  reset role;
  select count(*) into n from public.visit_brief_snapshots where request_id = b1; assert n = 0, 'snapshot removed when the share ends';
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  assert public.visit_clinic_brief(part, b1) is null, 'clinic reads nothing after the patient cancelled';
  reset role;
  -- ── the snapshot also goes when the share the patient chose has run out (daily housekeeping)
  perform set_config('request.jwt.claim.sub', p1::text, true);
  set local role authenticated;
  b2 := public.visit_request('GAP1', t2, true, 'vf2.1', true, false, 7, 'Asha K', 40, 'female', 'self', null, cs, run1);
  assert public.visit_brief_snapshot_set(b2, '{"reason":["x"]}'::jsonb);
  reset role;
  select count(*) into n from public.visit_brief_snapshots where request_id = b2; assert n = 1;
  perform public.visit_details_purge(7, 0);
  select count(*) into n from public.visit_brief_snapshots where request_id = b2; assert n = 1, 'a live share keeps its snapshot';
  update public.appointment_requests set share_expires_at = now() - interval '1 minute' where id = b2;
  perform public.visit_details_purge(7, 0);
  select count(*) into n from public.visit_brief_snapshots where request_id = b2; assert n = 0, 'an expired share loses its snapshot';
  raise notice 'VISIT GAPS OK';
  raise exception 'rollback the test data' using errcode = 'P0001';
end $$;
