-- Run against a LOCAL/scratch database with migrations applied (never the live one); ends in a deliberate
-- exception so nothing is kept. Synthetic accounts only. NOT run in the session that wrote it (no database there).
-- Covers 20261128000001_data_rights.sql: export is owner-only, tickets are capped and owner-scoped, withdrawal clears
-- consents, and account_erase_prepare removes the rows that have no cascade.
begin;
create extension if not exists pgtap with schema extensions;
select plan(1);
do $$
declare
  a uuid; b uuid; c1 uuid; t uuid; doc jsonb; r jsonb; n integer; pa uuid; pb uuid;
begin
  insert into auth.users (id, email) values (gen_random_uuid(), 'a@example.com') returning id into a;
  insert into auth.users (id, email) values (gen_random_uuid(), 'b@example.com') returning id into b;
  insert into public.patients (owner_user_id, age_years, sex) values (a, 40, 'F') returning id into pa;
  insert into public.patients (owner_user_id, age_years, sex) values (b, 41, 'M') returning id into pb;
  insert into public.cases (owner_user_id, patient_id, code, concern, title) values (a, pa, 'DR-A1', 'synthetic', 'Sample case A') returning id into c1;
  insert into public.cases (owner_user_id, patient_id, code, concern, title) values (b, pb, 'DR-B1', 'synthetic', 'Sample case B');

  -- export: only A's rows, no secrets
  perform set_config('request.jwt.claim.sub', a::text, true);
  doc := public.export_my_data();
  assert jsonb_array_length(doc -> 'cases') = 1, 'A sees exactly their own case';
  assert doc::text not like '%Sample case B%', 'no other person''s data';
  assert doc::text not like '%token_hash%', 'no share-link hash';

  -- tickets: own case only, status visible, capped at 5 per day
  t := public.support_ticket_create('report_error', c1, 'The report names the wrong medicine');
  begin perform public.support_ticket_create('report_error', (select id from public.cases where owner_user_id = b), 'not mine');
        raise exception 'foreign case accepted';
  exception when sqlstate 'PT004' then null; end;
  assert (select count(*) from public.support_ticket_list_mine()) = 1, 'A lists one ticket';
  perform set_config('request.jwt.claim.sub', b::text, true);
  assert (select count(*) from public.support_ticket_list_mine()) = 0, 'B sees none of A''s tickets';
  perform set_config('request.jwt.claim.sub', a::text, true);
  for n in 1..4 loop perform public.support_ticket_create('other', null, 'another request ' || n); end loop;
  begin perform public.support_ticket_create('other', null, 'one too many');
        raise exception 'cap not enforced';
  exception when sqlstate 'PT003' then null; end;
  assert public.admin_support_ticket_set(t, 'resolved', 'Fixed'), 'admin sets status';
  assert (select status from public.support_ticket_list_mine() where id = t) = 'resolved', 'owner sees the status';

  -- withdraw all consents
  update public.profiles set consented_at = now(), consent_version = 'v1' where user_id = a;
  r := public.consent_withdraw_all();
  assert (r ->> 'app_consent_cleared')::boolean, 'consent cleared';
  assert (select consented_at is null from public.profiles where user_id = a), 'profile consent cleared';

  -- erasure: rows with no cascade go
  insert into public.report_downloads (user_id, case_id, kind) values (a, c1, 'user');
  perform public.account_erase_prepare(a);
  assert (select count(*) from public.report_downloads where user_id = a) = 0, 'download log erased';
  delete from auth.users where id = a;
  assert (select count(*) from public.cases where owner_user_id = a) = 0, 'cases cascade';
  assert (select count(*) from public.support_tickets where owner_user_id = a) = 0, 'tickets cascade';
end $$;

select pass('all assertions in this file passed');
select * from finish();
rollback;
