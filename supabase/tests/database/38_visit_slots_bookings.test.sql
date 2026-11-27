-- Visit Flow v2, parts 2 and 3: clock slots, atomic holds, the status machine, expiry, shares, blocks, limits, health.
-- Run against a local database with migrations applied; it ends in a deliberate exception so nothing is kept.
-- (True two-connection concurrency cannot be shown inside one transaction; the per-clinic advisory lock is exercised by
-- company/engineering/visit-flow-api.md's two-session check. Here capacity is proven one request after another.)
do $$
declare
  ow uuid; staff_u uuid; p1 uuid; p2 uuid; p3 uuid; p4 uuid; stranger uuid; part uuid; part2 uuid; r record; n integer;
  part3 uuid; part4 uuid; t1 timestamptz; t2 timestamptz; t3 timestamptz; b1 uuid; b2 uuid; b3 uuid; cs uuid; run1 uuid; pat uuid; lk uuid; i integer;
  today date := public.ist_today();
begin
  insert into auth.users (id, email) values (gen_random_uuid(), 'ow@example.com') returning id into ow;
  insert into auth.users (id, email) values (gen_random_uuid(), 'st@example.com') returning id into staff_u;
  insert into auth.users (id, email) values (gen_random_uuid(), 'p1@example.com') returning id into p1;
  insert into auth.users (id, email) values (gen_random_uuid(), 'p2@example.com') returning id into p2;
  insert into auth.users (id, email) values (gen_random_uuid(), 'p3@example.com') returning id into p3;
  insert into auth.users (id, email) values (gen_random_uuid(), 'p4@example.com') returning id into p4;
  insert into auth.users (id, email) values (gen_random_uuid(), 'stranger@example.com') returning id into stranger;
  select c.id into part from public.admin_partner_create('SLOT1', 'Slot Clinic', 0, ow, 'clinic', 'Indore', 22.7, 75.8, null, '+919800011155', null, 'clinic', 30) c;
  select c.id into part2 from public.admin_partner_create('SLOT2', 'Second Clinic', 0, ow, 'clinic', 'Indore', 22.7, 75.8, null, '+919800011156', null, 'clinic', 30) c;
  assert public.admin_partner_member_add(part, 'ow@example.com');
  assert public.admin_partner_member_add(part2, 'ow@example.com');
  insert into public.partner_members (partner_id, user_id, role) values (part, staff_u, 'staff');
  t1 := ((today + 1 + time '10:00') at time zone 'Asia/Kolkata');
  t2 := ((today + 1 + time '10:30') at time zone 'Asia/Kolkata');
  t3 := ((today + 1 + time '11:00') at time zone 'Asia/Kolkata');

  -- ── no windows yet: nothing is bookable
  perform set_config('request.jwt.claim.sub', p1::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_slots_list('SLOT1', 14); assert n = 0, 'no windows, no slots';
  reset role;

  -- ── the clinic sets windows, slot length, capacity, leave
  perform set_config('request.jwt.claim.sub', staff_u::text, true);
  set local role authenticated;
  assert public.clinic_availability_set(part, '[{"weekday":0,"start":"10:00","end":"11:00"}]'::jsonb) = false, 'staff cannot set hours';
  assert public.clinic_booking_settings_set(part, 30, 1, 14, 0, 24) = false, 'staff cannot set slot length';
  select count(*) into n from public.clinic_availability_get(part); assert n = 0;
  reset role;
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  begin perform public.clinic_booking_settings_set(part, 25, 1, 14, 0, 24); raise exception 'bad length';
  exception when others then if sqlerrm !~ 'booking_settings_invalid' then raise; end if; end;
  begin perform public.clinic_availability_set(part, '[{"weekday":0,"start":"11:00","end":"10:00"}]'::jsonb); raise exception 'backwards';
  exception when others then if sqlerrm !~ 'availability_invalid' then raise; end if; end;
  begin perform public.clinic_availability_set(part, '[{"weekday":0,"start":"10:00","end":"12:00"},{"weekday":0,"start":"11:00","end":"13:00"}]'::jsonb); raise exception 'overlap';
  exception when others then if sqlerrm !~ 'availability_invalid' then raise; end if; end;
  begin perform public.clinic_availability_set(part, '[{"weekday":9,"start":"10:00","end":"11:00"}]'::jsonb); raise exception 'weekday';
  exception when others then if sqlerrm !~ 'availability_invalid' then raise; end if; end;
  assert public.clinic_booking_settings_set(part, 30, 1, 14, 0, 24);
  -- 10:00-11:30 every day: three 30-minute slots a day
  assert public.clinic_availability_set(part, (select jsonb_agg(jsonb_build_object('weekday', d, 'start', '10:00', 'end', '11:30')) from generate_series(0, 6) d));
  select count(*) into n from public.clinic_availability_get(part); assert n = 7;
  select * into r from public.clinic_booking_settings_get(part); assert r.slot_minutes = 30 and r.capacity = 1 and r.timezone = 'Asia/Kolkata';
  reset role;

  perform set_config('request.jwt.claim.sub', p1::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_slots_list('SLOT1', 1); assert n <= 3, 'one day is at most three slots';
  select count(*) into n from public.clinic_slots_list('SLOT1', 14); assert n between 39 and 42, 'about 14 days x 3 slots (today may be partly past)';
  select count(*) into n from public.clinic_slots_list('SLOT1', 14) where slot_start = t1 and slot_end = t2; assert n = 1, 'slot length is 30 minutes, India time';
  select count(*) into n from public.clinic_slots_list('NOSUCH', 14); assert n = 0, 'unknown clinic: nothing';
  reset role;
  -- leave day
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  assert public.clinic_closure_set(part, today + 3, true) = 0;
  select count(*) into n from public.clinic_closures_get(part); assert n = 1;
  reset role;
  perform set_config('request.jwt.claim.sub', p1::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_slots_list('SLOT1', 14) where (slot_start at time zone 'Asia/Kolkata')::date = today + 3; assert n = 0, 'a closed day has no slots';
  reset role;
  raise notice 'SLOTS OK';

  -- ── a case the patient can share
  insert into public.patients (owner_user_id, age_years, sex) values (p1, 40, 'F') returning id into pat;
  insert into public.cases (owner_user_id, patient_id, code, concern) values (p1, pat, 'C-VF', 'knee') returning id into cs;
  insert into public.workflow_runs (owner_user_id, case_id, definition, definition_version, status) values (p1, cs, 'review', '1', 'complete') returning id into run1;
  insert into public.analysis_artifacts (owner_user_id, case_id, run_id, kind, schema_version, status, payload) values (p1, cs, run1, 'case_report', 'case_report.v3', 'ok', '{"t":1}');

  -- ── request: consent v2, details, a specific slot
  perform set_config('request.jwt.claim.sub', p1::text, true);
  set local role authenticated;
  begin perform public.visit_request('SLOT1', t1, false, 'v2', false, false, 30, 'Asha', 40, 'female', 'self', null); raise exception 'consent';
  exception when others then if sqlerrm !~ 'consent_required' then raise; end if; end;
  begin perform public.visit_request('SLOT1', t1, true, 'v2', false, false, 30, '', 40, 'female', 'self', null); raise exception 'name';
  exception when others then if sqlerrm !~ 'details_invalid' then raise; end if; end;
  begin perform public.visit_request('SLOT1', t1, true, 'v2', false, true, 30, 'Asha', 40, 'female', 'self', null); raise exception 'share contact without contact';
  exception when others then if sqlerrm !~ 'details_invalid' then raise; end if; end;
  begin perform public.visit_request('SLOT1', t1, true, 'v2', true, false, 30, 'Asha', 40, 'female', 'self', null); raise exception 'brief without a case';
  exception when others then if sqlerrm !~ 'share_invalid' then raise; end if; end;
  begin perform public.visit_request('SLOT1', t1, true, 'v2', false, false, 90, 'Asha', 40, 'female', 'self', null); raise exception 'share days';
  exception when others then if sqlerrm !~ 'share_invalid' then raise; end if; end;
  begin perform public.visit_request('SLOT1', t1 + interval '7 minutes', true, 'v2', false, false, 30, 'Asha', 40, 'female', 'self', null); raise exception 'off the grid';
  exception when others then if sqlerrm !~ 'slot_unavailable' then raise; end if; end;
  assert public.visit_request('NOSUCH', t1, true, 'v2', false, false, 30, 'Asha', 40, 'female', 'self', null) is null, 'unknown clinic';
  b1 := public.visit_request('SLOT1', t1, true, 'v2', true, true, 14, 'Asha K', 40, 'female', 'self', '+91 98000 11166', cs, run1);
  assert b1 is not null;
  -- one waiting request per patient per clinic
  begin perform public.visit_request('SLOT1', t2, true, 'v2', false, false, 30, 'Asha K', 40, 'female', 'self', null); raise exception 'second at same clinic';
  exception when others then if sqlerrm !~ 'already_requested_here' then raise; end if; end;
  -- the patient never sees counts: that slot just disappears from the list
  select count(*) into n from public.clinic_slots_list('SLOT1', 14) where slot_start = t1; assert n = 0, 'the held slot is no longer offered (capacity 1)';
  select * into r from public.visit_my_list() where id = b1;
  assert r.status = 'requested' and r.clinic_phone is null and r.share_brief and r.share_contact and r.share_active, 'my booking: waiting, phone hidden, share active';
  reset role;
  select * into r from public.appointment_requests where id = b1;
  assert r.consent_version = 'v2' and r.share_brief and r.share_contact and r.share_expires_at between now() + interval '13 days' and now() + interval '15 days', 'consent v2 record';
  assert r.expires_at <= r.slot_start and r.expires_at <= now() + interval '24 hours' + interval '1 minute', 'expires in 24h or before the slot';
  select * into r from public.case_share_links where id = (select link_id from public.appointment_requests where id = b1);
  assert r.note is null, 'the patient details never go into the case row';
  assert r.expires_at between now() + interval '13 days' and now() + interval '15 days', 'the share lasts the days the patient chose';
  select count(*) into n from public.notices where type = 'new_request' and target_id = b1 and user_id = ow; assert n = 1, 'the owner is told';
  select count(*) into n from public.notices where target_id = b1 and (title || ' ' || body) ~* 'asha|knee|40|female'; assert n = 0, 'no name or health detail in any notice';

  -- ── capacity 1: another patient cannot take the same slot
  perform set_config('request.jwt.claim.sub', p2::text, true);
  set local role authenticated;
  begin perform public.visit_request('SLOT1', t1, true, 'v2', false, false, 30, 'Bina', 30, 'female', 'self', null); raise exception 'full';
  exception when others then if sqlerrm !~ 'slot_unavailable' then raise; end if; end;
  b2 := public.visit_request('SLOT1', t2, true, 'v2', false, false, 30, 'Bina', 30, 'female', 'someone_else', null); assert b2 is not null;
  reset role;
  raise notice 'REQUEST + CAPACITY OK';

  -- capacity 2: two bookings fit, a third does not (slot t3)
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  assert public.clinic_booking_settings_set(part, 30, 2, 14, 0, 24);
  reset role;
  perform set_config('request.jwt.claim.sub', p3::text, true);
  set local role authenticated;
  b3 := public.visit_request('SLOT1', t2, true, 'v2', false, false, 30, 'Chitra', 50, 'female', 'self', null); assert b3 is not null, 'capacity 2 takes a second booking';
  reset role;
  perform set_config('request.jwt.claim.sub', p4::text, true);
  set local role authenticated;
  begin perform public.visit_request('SLOT1', t2, true, 'v2', false, false, 30, 'Dev', 50, 'male', 'self', null); raise exception 'third must fail';
  exception when others then if sqlerrm !~ 'slot_unavailable' then raise; end if; end;
  reset role;
  select count(*) into n from public.appointment_requests where partner_id = part and slot_start = t2 and status = 'requested'; assert n = 2, 'never more than capacity';

  -- ── clinic side: list, details block, staff may confirm and decline
  perform set_config('request.jwt.claim.sub', staff_u::text, true);
  set local role authenticated;
  select * into r from public.visit_clinic_list(part) where id = b1;
  assert r.patient_name = 'Asha K' and r.patient_age = 40 and r.patient_sex = 'female' and r.status = 'requested', 'details block while waiting';
  assert r.patient_contact is null, 'contact is held back until confirmed';
  assert r.link_id is not null and r.share_brief, 'the brief is there because the patient shared it';
  assert public.visit_clinic_decide(part, b1, 'confirm', 'See you');
  assert public.visit_clinic_decide(part, b1, 'confirm') = false, 'cannot answer twice';
  assert public.visit_clinic_decide(part, b2, 'decline');
  begin perform public.visit_clinic_decide(part, b3, 'maybe'); raise exception 'bad action';
  exception when others then if sqlerrm !~ 'action_invalid' then raise; end if; end;
  select * into r from public.visit_clinic_list(part) where id = b1; assert r.status = 'confirmed' and r.patient_contact = '+91 98000 11166', 'contact shown once confirmed';
  select * into r from public.visit_clinic_list(part) where id = b2; assert r.status = 'declined' and r.patient_name is null, 'no details after a decline';
  reset role;
  perform set_config('request.jwt.claim.sub', stranger::text, true);
  set local role authenticated;
  select count(*) into n from public.visit_clinic_list(part); assert n = 0, 'a stranger sees no bookings';
  assert public.visit_clinic_decide(part, b3, 'confirm') = false, 'a stranger cannot decide';
  assert public.visit_clinic_cancel(part, b1) = false;
  reset role;
  select count(*) into n from public.notices where user_id = p1 and type = 'confirmed' and target_id = b1; assert n = 1;
  select count(*) into n from public.notices where user_id = p2 and type = 'declined' and target_id = b2; assert n = 1;
  select count(*) into n from public.notices where type in ('confirmed', 'declined') and body ~* 'asha|bina|knee'; assert n = 0, 'no names in notices';
  -- the declined patient's share is revoked
  perform set_config('request.jwt.claim.sub', p2::text, true);
  set local role authenticated;
  select * into r from public.visit_my_list() where id = b2; assert r.status = 'declined' and r.clinic_phone is null;
  reset role;
  raise notice 'CLINIC ACTIONS OK';

  -- ── propose another time: held for the patient, accept or decline
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  begin perform public.visit_clinic_propose(part, b3, t2); raise exception 'same time is not another time';
  exception when others then if sqlerrm !~ 'slot_unavailable' then raise; end if; end;
  begin perform public.visit_clinic_propose(part, b3, t2 + interval '5 minutes'); raise exception 'off grid';
  exception when others then if sqlerrm !~ 'slot_unavailable' then raise; end if; end;
  reset role;
  perform set_config('request.jwt.claim.sub', stranger::text, true);
  set local role authenticated;
  assert public.visit_clinic_propose(part, b3, t3) = false, 'a stranger cannot propose';
  reset role;
  perform set_config('request.jwt.claim.sub', staff_u::text, true);
  set local role authenticated;
  assert public.visit_clinic_propose(part, b3, t3, 'Earlier is full'), 'staff may propose';
  select * into r from public.visit_clinic_list(part) where id = b3; assert r.status = 'proposed_other_time' and r.slot_start = t3 and r.requested_start = t2;
  reset role;
  select count(*) into n from public.notices where user_id = p3 and type = 'proposed_other_time' and target_id = b3; assert n = 1;
  perform set_config('request.jwt.claim.sub', p3::text, true);
  set local role authenticated;
  assert public.visit_patient_respond(b3, true);
  assert public.visit_patient_respond(b3, true) = false, 'answer once';
  select * into r from public.visit_my_list() where id = b3; assert r.status = 'confirmed' and r.slot_start = t3 and r.clinic_phone is not null, 'accepted: confirmed, phone shown';
  reset role;
  select count(*) into n from public.notices where type = 'proposal_accepted' and target_id = b3 and user_id = ow; assert n = 1;
  raise notice 'PROPOSE OK';

  -- ── cancel: by the clinic (confirmed) and by the patient; revoking removes the clinic's access
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  assert public.visit_clinic_cancel(part, b1, 'Doctor on leave');
  assert public.visit_clinic_cancel(part, b1) = false, 'already cancelled';
  select * into r from public.visit_clinic_list(part) where id = b1; assert r.status = 'cancelled_by_clinic' and r.link_id is null and r.patient_name is null;
  reset role;
  select count(*) into n from public.notices where user_id = p1 and type = 'cancelled_by_clinic' and target_id = b1; assert n = 1, 'patient told';
  assert (select revoked_at is not null from public.case_share_links where id = (select link_id from public.appointment_requests where id = b1)), 'the clinic lost the brief when it cancelled';
  perform set_config('request.jwt.claim.sub', p3::text, true);
  set local role authenticated;
  assert public.visit_patient_cancel(b3);
  assert public.visit_patient_cancel(b3) = false;
  reset role;
  select count(*) into n from public.notices where user_id = ow and type = 'cancelled_by_patient' and target_id = b3; assert n = 1, 'clinic told';
  select count(*) into n from public.notices where type in ('cancelled_by_clinic', 'cancelled_by_patient', 'proposed_other_time') and body ~* 'asha|chitra|bina'; assert n = 0;
  raise notice 'CANCEL OK';

  -- ── patient shares: visible, revocable; revoking cancels the booking and closes access
  perform set_config('request.jwt.claim.sub', p1::text, true);
  set local role authenticated;
  select count(*) into n from public.case_share_list(); assert n = 0, 'the old list still hides clinic links';
  select count(*) into n from public.visit_shares_list(); assert n = 1, 'the new list shows them';
  assert (select s.active from public.visit_shares_list() s limit 1) = false, 'already revoked by the clinic cancel';
  b1 := public.visit_request('SLOT1', t1, true, 'v2', true, false, 30, 'Asha K', 40, 'female', 'self', null, cs, run1);
  select s.link_id into lk from public.visit_shares_list() s where s.active; assert lk is not null, 'a fresh active share';
  reset role;
  perform set_config('request.jwt.claim.sub', stranger::text, true);
  set local role authenticated;
  assert (select s.revoked from public.visit_share_revoke(lk) s) = false, 'someone else cannot revoke it';
  reset role;
  perform set_config('request.jwt.claim.sub', p1::text, true);
  set local role authenticated;
  select * into r from public.visit_share_revoke(lk); assert r.revoked and r.booking_id = b1 and r.partner_id = part;
  assert (select s.revoked from public.visit_share_revoke(lk) s) = false, 'second revoke is a no-op';
  select * into r from public.visit_my_list() where id = b1; assert r.status = 'cancelled_by_patient' and not r.share_active, 'revoking cancelled the booking';
  reset role;
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_inbox_open(part, lk); assert n = 0, 'the clinic can no longer open the brief';
  reset role;
  select count(*) into n from public.notices where user_id = ow and type = 'cancelled_by_patient' and target_id = b1; assert n = 1;
  raise notice 'SHARES OK';

  -- ── expiry sweep: unanswered requests expire, both sides told, share revoked
  perform set_config('request.jwt.claim.sub', p1::text, true);
  set local role authenticated;
  b1 := public.visit_request('SLOT1', t1, true, 'v2', true, false, 30, 'Asha K', 40, 'female', 'self', null, cs, run1);
  reset role;
  select count(*) into n from public.visit_expire_sweep(); assert n = 0, 'nothing is overdue yet';
  update public.appointment_requests set expires_at = now() - interval '1 minute' where id = b1;
  select count(*) into n from public.clinic_slots_list('SLOT1', 14) where false; -- (function exists for system callers too)
  select count(*) into n from public.visit_expire_sweep() where id = b1; assert n = 1, 'expired';
  select count(*) into n from public.visit_expire_sweep() where id = b1; assert n = 0, 'only once';
  select * into r from public.appointment_requests where id = b1; assert r.status = 'expired';
  select count(*) into n from public.notices where type = 'expired' and target_id = b1; assert n >= 2, 'patient and clinic are both told';
  select count(*) into n from public.notices where type = 'expired' and body ~* 'asha|knee'; assert n = 0;
  assert (select revoked_at is not null from public.case_share_links where id = r.link_id), 'share revoked on expiry';
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  assert public.visit_clinic_decide(part, b1, 'confirm') = false, 'an expired request cannot be confirmed';
  reset role;
  raise notice 'EXPIRY OK';

  -- ── attendance maps to completed / no_show (and the old attendance mark)
  perform set_config('request.jwt.claim.sub', p4::text, true);
  set local role authenticated;
  b3 := public.visit_request('SLOT1', t3, true, 'v2', false, false, 30, 'Dev', 50, 'male', 'self', null); reset role;
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  assert public.visit_clinic_decide(part, b3, 'confirm');
  assert public.visit_clinic_attendance(part, b3, 'came') = false, 'too early';
  reset role;
  update public.appointment_requests set slot_start = now() - interval '40 minutes', slot_end = now() - interval '10 minutes', preferred_date = today where id = b3;
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  assert public.visit_clinic_attendance(part, b3, 'no_show');
  select * into r from public.visit_clinic_list(part) where id = b3; assert r.status = 'no_show';
  reset role;
  assert (select attendance from public.appointment_requests where id = b3) = 'no_show', 'old attendance mark kept';
  raise notice 'ATTENDANCE OK';

  -- ── abuse: three waiting at once is the limit (one request per clinic, so four clinics are used)
  select c.id into part3 from public.admin_partner_create('SLOT3', 'Third Clinic', 0, ow, 'clinic', 'Indore', 22.7, 75.8, null, '+919800011157', null, 'clinic', 30) c;
  select c.id into part4 from public.admin_partner_create('SLOT4', 'Fourth Clinic', 0, ow, 'clinic', 'Indore', 22.7, 75.8, null, '+919800011158', null, 'clinic', 30) c;
  insert into public.partner_members (partner_id, user_id, role) values (part3, ow, 'owner'), (part4, ow, 'owner');
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  assert public.clinic_booking_settings_set(part2, 30, 5, 14, 0, 24);
  for r in select x from unnest(array[part2, part3, part4]) x loop
    assert public.clinic_availability_set(r.x, (select jsonb_agg(jsonb_build_object('weekday', d, 'start', '10:00', 'end', '11:30')) from generate_series(0, 6) d));
  end loop;
  reset role;
  perform set_config('request.jwt.claim.sub', stranger::text, true);
  set local role authenticated;
  perform public.visit_request('SLOT1', ((today + 2 + time '10:00') at time zone 'Asia/Kolkata'), true, 'v2', false, false, 30, 'Eka', 33, 'other', 'self', null);
  perform public.visit_request('SLOT2', t1, true, 'v2', false, false, 30, 'Eka', 33, 'other', 'self', null);
  perform public.visit_request('SLOT3', t1, true, 'v2', false, false, 30, 'Eka', 33, 'other', 'self', null);
  begin perform public.visit_request('SLOT4', t1, true, 'v2', false, false, 30, 'Eka', 33, 'other', 'self', null); raise exception 'fourth pending';
  exception when others then if sqlerrm !~ 'too_many_pending' then raise; end if; end;
  reset role;
  -- block: the clinic blocks the patient of booking b3 (p4); the patient only sees "not available"
  perform set_config('request.jwt.claim.sub', staff_u::text, true);
  set local role authenticated;
  assert public.clinic_patient_block(part, b3, true) = false, 'staff cannot block';
  reset role;
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  assert public.clinic_patient_block(part, b3, true);
  select count(*) into n from public.clinic_blocks_list(part); assert n = 1;
  select patient_blocked into r from public.visit_clinic_list(part) where id = b3; assert r.patient_blocked;
  reset role;
  perform set_config('request.jwt.claim.sub', p4::text, true);
  set local role authenticated;
  begin perform public.visit_request('SLOT1', ((today + 4 + time '10:00') at time zone 'Asia/Kolkata'), true, 'v2', false, false, 30, 'Dev', 50, 'male', 'self', null); raise exception 'blocked';
  exception when others then if sqlerrm !~ 'slot_unavailable' then raise; end if; end;
  reset role;
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  assert public.clinic_patient_block(part, b3, false);
  select count(*) into n from public.clinic_blocks_list(part); assert n = 0;
  reset role;
  select count(*) into n from public.visit_audit where action in ('patient_blocked', 'patient_unblocked') and partner_id = part; assert n = 2, 'block and unblock are audited';
  raise notice 'ABUSE LIMITS OK';

  -- ── old endpoints still work on old rows (day-part), and new rows are handled by them too
  perform set_config('request.jwt.claim.sub', p2::text, true);
  set local role authenticated;
  b2 := public.appointment_request('SLOT2', today + 5, 'morning', 'Old way', true);
  assert b2 is not null, 'legacy request still works';
  reset role;
  perform set_config('request.jwt.claim.sub', ow::text, true);
  set local role authenticated;
  assert public.clinic_appointment_decide(part2, b2, 'confirmed', 'ok');
  reset role;
  perform set_config('request.jwt.claim.sub', p2::text, true);
  set local role authenticated;
  assert public.appointment_cancel(b2), 'legacy cancel still works';
  reset role;
  assert (select status from public.appointment_requests where id = b2) = 'cancelled';

  -- ── health view and retention
  select * into r from public.admin_booking_health(30) where partner_id = part;
  assert r.requests >= 4 and r.expired >= 1 and r.cancelled >= 2 and r.answered_within_24h >= 2 and r.no_show = 1, 'health counts';
  select count(*) into n from public.visit_details_purge(0, 0) where false;
  update public.appointment_requests set decided_at = now() - interval '8 days' where status in ('declined', 'expired', 'cancelled_by_clinic', 'cancelled_by_patient');
  assert public.visit_details_purge(7, 0) >= 1, 'details of ended bookings are removed after a week';
  select count(*) into n from public.appointment_patient_details d join public.appointment_requests q on q.id = d.request_id where q.status = 'declined'; assert n = 0;
  -- details go with the request
  delete from public.appointment_requests where id = b3;
  select count(*) into n from public.appointment_patient_details where request_id = b3; assert n = 0, 'details are deleted with the request';
  select count(*) into n from information_schema.routine_privileges
   where routine_name in ('visit_expire_sweep', 'admin_booking_health', 'visit_details_purge', 'visit_lock_clinic', 'visit_slots', 'visit_held') and grantee in ('authenticated', 'anon', 'public');
  assert n = 0, 'system and helper functions are closed to clients';
  select count(*) into n from information_schema.role_table_grants
   where table_name in ('clinic_availability', 'clinic_booking_settings', 'clinic_closures', 'appointment_patient_details', 'clinic_patient_blocks') and grantee in ('authenticated', 'anon', 'public');
  assert n = 0, 'no direct table grants';
  raise notice 'ALL VISIT BOOKING ASSERTIONS PASSED';
  raise exception 'rollback the test data' using errcode = 'P0001';
end $$;
