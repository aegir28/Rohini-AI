-- Run against a local database with migrations applied; everything runs in one transaction that is rolled back.
begin;
create extension if not exists pgtap with schema extensions;
select plan(1);
do $$
declare
  pt uuid; doc uuid; stranger uuid; part uuid; r record; n integer; rq uuid; rq2 uuid; today date := public.ist_today();
  d date; wd integer;
begin
  insert into auth.users (id, email) values (gen_random_uuid(), 'patient@example.com') returning id into pt;
  insert into auth.users (id, email) values (gen_random_uuid(), 'doctor@example.com') returning id into doc;
  insert into auth.users (id, email) values (gen_random_uuid(), 'stranger@example.com') returning id into stranger;
  select c.id into part from public.admin_partner_create('SCHED1', 'Schedule Clinic', 0, doc, 'clinic', 'Indore', 22.7, 75.8, null, '+919800011133', null, 'clinic', 30) c;
  assert public.admin_partner_member_add(part, 'doctor@example.com');
  d := today + 2; wd := extract(isodow from d)::int - 1;

  -- no schedule set: every part of every day is open (as before this migration)
  perform set_config('request.jwt.claim.sub', pt::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_open_slots('SCHED1'); assert n = 42, '14 days x 3 parts';
  select count(*) into n from public.clinic_open_slots('SCHED1') where not is_open; assert n = 0, 'all open without a schedule';
  select count(*) into n from public.clinic_open_slots('NOSUCH'); assert n = 0, 'unknown clinic: nothing, not an error';
  reset role;

  -- only a member can set or read the schedule
  perform set_config('request.jwt.claim.sub', stranger::text, true);
  set local role authenticated;
  assert public.clinic_schedule_set(part, '[{"weekday":0,"slot":"morning","capacity":1}]'::jsonb) = false, 'non-member cannot set';
  select count(*) into n from public.clinic_schedule_get(part); assert n = 0;
  reset role;
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  begin perform public.clinic_schedule_set(part, '[{"weekday":9,"slot":"morning","capacity":1}]'::jsonb); raise exception 'bad weekday';
  exception when others then if sqlerrm !~ 'schedule_invalid' then raise; end if; end;
  begin perform public.clinic_schedule_set(part, '[{"weekday":1,"slot":"night","capacity":1}]'::jsonb); raise exception 'bad slot';
  exception when others then if sqlerrm !~ 'schedule_invalid' then raise; end if; end;
  begin perform public.clinic_schedule_set(part, '[{"weekday":1,"slot":"morning","capacity":999}]'::jsonb); raise exception 'bad capacity';
  exception when others then if sqlerrm !~ 'schedule_invalid' then raise; end if; end;
  begin perform public.clinic_schedule_set(part, '{"a":1}'::jsonb); raise exception 'not an array';
  exception when others then if sqlerrm !~ 'schedule_invalid' then raise; end if; end;
  -- open only the morning of the weekday of d, with room for exactly one
  assert public.clinic_schedule_set(part, jsonb_build_array(jsonb_build_object('weekday', wd, 'slot', 'morning', 'capacity', 1)));
  select count(*) into n from public.clinic_schedule_get(part); assert n = 1;
  reset role;

  -- the patient now sees only that part of that weekday as open
  perform set_config('request.jwt.claim.sub', pt::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_open_slots('SCHED1') where is_open;
  assert n >= 1 and n <= 2, 'one weekday morning in 14 days is open once or twice';
  select count(*) into n from public.clinic_open_slots('SCHED1') where is_open and slot <> 'morning'; assert n = 0, 'only mornings';
  begin perform public.appointment_request('SCHED1', d, 'evening', null, true); raise exception 'closed part must be refused';
  exception when others then if sqlerrm !~ 'appointment_slot_unavailable' then raise; end if; end;
  rq := public.appointment_request('SCHED1', d, 'morning', 'Asha', true); assert rq is not null, 'the open morning takes a request';
  reset role;

  -- it is now full (capacity 1): another patient cannot take it, and the first one's request still counts
  perform set_config('request.jwt.claim.sub', stranger::text, true);
  set local role authenticated;
  select is_open into r from public.clinic_open_slots('SCHED1') where day = d and slot = 'morning'; assert r.is_open = false, 'full';
  begin perform public.appointment_request('SCHED1', d, 'morning', null, true); raise exception 'full must be refused';
  exception when others then if sqlerrm !~ 'appointment_slot_unavailable' then raise; end if; end;
  reset role;

  -- clearing the schedule opens everything again
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  assert public.clinic_schedule_set(part, '[]'::jsonb);
  select count(*) into n from public.clinic_schedule_get(part); assert n = 0;
  -- confirm the request, then attendance
  assert public.clinic_appointment_decide(part, rq, 'confirmed', 'ok');
  assert public.clinic_appointment_attendance(part, rq, 'came') = false, 'a future day cannot be marked yet';
  begin perform public.clinic_appointment_attendance(part, rq, 'late'); raise exception 'bad attendance';
  exception when others then if sqlerrm !~ 'attendance_invalid' then raise; end if; end;
  reset role;
  raise notice 'SCHEDULE + SLOTS OK';

  -- attendance on a day that has come (move the appointment to today)
  update public.appointment_requests set preferred_date = today where id = rq;
  perform set_config('request.jwt.claim.sub', stranger::text, true);
  set local role authenticated;
  assert public.clinic_appointment_attendance(part, rq, 'no_show') = false, 'non-member cannot mark';
  reset role;
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  assert public.clinic_appointment_attendance(part, rq, 'no_show');
  select attendance into r from public.clinic_appointments(part) where id = rq; assert r.attendance = 'no_show';
  reset role;
  raise notice 'ATTENDANCE OK';

  -- reminders: confirmed, tomorrow, not yet reminded, once
  update public.appointment_requests set preferred_date = today + 1 where id = rq;
  select count(*) into n from public.appointment_reminders_due() where id = rq and patient_user_id = pt; assert n = 1, 'due tomorrow';
  perform public.appointment_reminder_mark(rq);
  select count(*) into n from public.appointment_reminders_due() where id = rq; assert n = 0, 'reminded once only';
  update public.appointment_requests set status = 'declined', reminder_sent_at = null where id = rq;
  select count(*) into n from public.appointment_reminders_due() where id = rq; assert n = 0, 'a declined request is never reminded';
  select count(*) into n from information_schema.routine_privileges
   where routine_name in ('appointment_reminders_due', 'appointment_reminder_mark', 'clinic_slot_open') and grantee in ('authenticated', 'anon', 'public');
  assert n = 0, 'system and helper functions are not reachable by signed-in users';
  raise notice 'REMINDERS OK';
  raise notice 'ALL SCHEDULE ASSERTIONS PASSED';
end $$;

select pass('all assertions in this file passed');
select * from finish();
rollback;
