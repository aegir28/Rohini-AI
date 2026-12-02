-- Run against a local database with migrations applied; everything runs in one transaction that is rolled back.
-- Phone numbers are obviously fake test numbers. No real data.
begin;
create extension if not exists pgtap with schema extensions;
select plan(1);
do $$
declare
  pt uuid; pt2 uuid; part uuid; rq uuid; rq2 uuid; rq3 uuid; did uuid; r record; n integer; ok boolean;
begin
  insert into auth.users (id, email) values (gen_random_uuid(), 'patient@example.com') returning id into pt;
  insert into auth.users (id, email) values (gen_random_uuid(), 'patient2@example.com') returning id into pt2;
  select c.id into part from public.admin_partner_create('REMIND1', 'Reminder Clinic', 0, pt2, 'clinic', 'Indore', 22.7, 75.8, null, '+919800011144', null, 'clinic', 30) c;
  insert into public.appointment_requests (partner_id, patient_user_id, preferred_date, slot, is_new_patient, status)
    values (part, pt, public.ist_today() + 1, 'morning', true, 'confirmed') returning id into rq;
  insert into public.appointment_requests (partner_id, patient_user_id, preferred_date, slot, is_new_patient, status)
    values (part, pt, public.ist_today() + 1, 'afternoon', true, 'confirmed') returning id into rq2;
  insert into public.appointment_requests (partner_id, patient_user_id, preferred_date, slot, is_new_patient, status)
    values (part, pt, public.ist_today() + 1, 'evening', true, 'requested') returning id into rq3;

  -- the patient's own choice; an external channel needs a valid number and a consent version
  perform set_config('request.jwt.claim.sub', pt::text, true);
  set local role authenticated;
  begin perform public.reminder_preference_set('sms', null, 'en', 'v1'); raise exception 'number required';
  exception when sqlstate '22023' then null; end;
  begin perform public.reminder_preference_set('sms', '+919999900001', 'en', null); raise exception 'consent version required';
  exception when sqlstate '22023' then null; end;
  begin perform public.reminder_preference_set('sms', '12345', 'en', 'v1'); raise exception 'bad number';
  exception when sqlstate '22023' then null; end;
  perform public.reminder_preference_set('sms', '+919999900001', 'hi', 'v1');
  select * into r from public.reminder_preference_get();
  assert r.channel = 'sms' and r.has_phone and r.consent_at is not null and r.opted_out_at is null;
  reset role;

  -- the system role sees only consenting, not opted-out patients
  select count(*) into n from public.reminder_target_for(pt); assert n = 1, 'consenting patient is a target';
  select count(*) into n from public.reminder_target_for(pt2); assert n = 0, 'no preference: not a target';

  -- claim: once only, whatever the channel; cost ledger row written with it
  select * into r from public.reminder_delivery_claim(rq, 'sms', 'testprov', 10, 24);
  assert r.outcome = 'claimed' and r.delivery_id is not null; did := r.delivery_id;
  select count(*) into n from public.reminder_cost_ledger where delivery_id = did and cost_paise = 24 and basis = 'estimate';
  assert n = 1, 'one ledger row per message';
  select * into r from public.reminder_delivery_claim(rq, 'sms', 'other', 10, 24);
  assert r.outcome = 'duplicate' and r.delivery_id is null, 'never claimed twice';
  select count(*) into n from public.reminder_cost_ledger; assert n = 1, 'a duplicate adds no cost row';
  select * into r from public.reminder_delivery_claim(rq3, 'sms', 'testprov', 10, 24);
  assert r.outcome = 'not_due', 'an unconfirmed request is not due';

  -- per-clinic daily cap
  select * into r from public.reminder_delivery_claim(rq2, 'sms', 'testprov', 1, 24);
  assert r.outcome = 'cap', 'cap of 1 already used';

  -- results and webhook updates move forward only
  perform public.reminder_delivery_result(did, 'sent', 'msg-test-1', null);
  assert (select status from public.reminder_deliveries where id = did) = 'sent';
  assert public.reminder_delivery_status_update('testprov', 'msg-test-1', 'delivered', null), 'sent to delivered';
  assert not public.reminder_delivery_status_update('testprov', 'msg-test-1', 'sent', null), 'never backwards';
  assert not public.reminder_delivery_status_update('testprov', 'unknown-id', 'delivered', null), 'unknown message: no change';
  assert not public.reminder_delivery_status_update('testprov', 'msg-test-1', 'bogus', null), 'unknown status refused';

  -- cost summary is an aggregate
  select * into r from public.reminder_cost_summary(public.ist_today()) where partner_id = part;
  assert r.messages = 1 and r.cost_paise = 24;

  -- STOP erases the number and consent, and the patient stops being a target
  assert public.reminder_opt_out_by_phone('+919999900001') = 1;
  select count(*) into n from public.reminder_target_for(pt); assert n = 0, 'opted out: not a target';
  select count(*) into n from public.reminder_preferences where patient_user_id = pt and phone is null and consent_at is null and opted_out_at is not null;
  assert n = 1, 'number and consent erased';
  assert public.reminder_opt_out_by_phone('+919999900001') = 0, 'idempotent';

  -- only the patient, in the app, switches it on again
  perform set_config('request.jwt.claim.sub', pt::text, true);
  set local role authenticated;
  perform public.reminder_preference_set('sms', '+919999900001', 'en', 'v1');
  reset role;
  select count(*) into n from public.reminder_target_for(pt); assert n = 1, 'explicit re-opt-in';

  -- the table constraint: an external channel without consent is impossible
  begin
    insert into public.reminder_preferences (patient_user_id, channel, phone) values (pt2, 'sms', '+919999900002');
    raise exception 'constraint must refuse';
  exception when check_violation then null; end;

  -- no signed-in role can reach system functions or tables
  select count(*) into n from information_schema.routine_privileges
   where routine_name in ('reminder_target_for', 'reminder_delivery_claim', 'reminder_delivery_result',
                          'reminder_delivery_status_update', 'reminder_opt_out_by_phone', 'reminder_cost_summary')
     and grantee in ('authenticated', 'anon', 'public');
  assert n = 0, 'system functions are not reachable by signed-in users';
  select count(*) into n from information_schema.role_table_grants
   where table_name in ('reminder_preferences', 'reminder_deliveries', 'reminder_cost_ledger')
     and grantee in ('authenticated', 'anon', 'public', 'service_role');
  assert n = 0, 'no table grants';

  -- erasing the account erases the preference
  delete from auth.users where id = pt;
  select count(*) into n from public.reminder_preferences where patient_user_id = pt; assert n = 0, 'cascade';

  raise notice 'ALL REMINDER CHANNEL ASSERTIONS PASSED';
end $$;

select pass('all assertions in this file passed');
select * from finish();
rollback;
