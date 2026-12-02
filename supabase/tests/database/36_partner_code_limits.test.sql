-- Run against a LOCAL/scratch database with migrations applied (never the live one); runs in one transaction that is rolled back,
-- so nothing is kept. Synthetic accounts only. Not run in the session that wrote it (no database there).
begin;
create extension if not exists pgtap with schema extensions;
select plan(1);
do $$
declare
  a uuid; b uuid; c uuid; adm uuid; pid uuid; r record; n integer;
begin
  insert into auth.users (id, email) values (gen_random_uuid(), 'a@example.com') returning id into a;
  insert into auth.users (id, email) values (gen_random_uuid(), 'b@example.com') returning id into b;
  insert into auth.users (id, email) values (gen_random_uuid(), 'c@example.com') returning id into c;
  insert into auth.users (id, email) values (gen_random_uuid(), 'admin@example.com') returning id into adm;
  select p.id into pid from public.admin_partner_create('LIMIT1', 'Limit Clinic', 1, adm, 'clinic', 'Indore', 22.7, 75.8, null, '+919800011177', null, 'clinic', 30) p;

  -- default: no cap, no expiry (unchanged behaviour)
  assert (select max_redemptions is null and expires_at is null from public.partners where id = pid), 'defaults are unlimited';
  perform public.partner_redeem(a, 'limit1');

  -- a cap of 2: the third distinct account is refused like an unknown code
  assert public.admin_partner_set_limits(pid, 2, null), 'limits set';
  perform public.partner_redeem(b, 'LIMIT1');
  begin perform public.partner_redeem(c, 'LIMIT1'); raise exception 'cap not enforced';
  exception when sqlstate 'PT002' then null; end;
  select count(*) into n from public.partner_code_check(c, 'LIMIT1'); assert n = 0, 'check shows nothing when exhausted';

  -- clearing the cap lets it through again
  perform public.admin_partner_set_limits(pid, null, null);
  perform public.partner_redeem(c, 'LIMIT1');

  -- expiry in the past: refused; in the future: allowed
  insert into auth.users (id, email) values (gen_random_uuid(), 'd@example.com') returning id into a;
  perform public.admin_partner_set_limits(pid, null, now() - interval '1 minute');
  begin perform public.partner_redeem(a, 'LIMIT1'); raise exception 'expiry not enforced';
  exception when sqlstate 'PT002' then null; end;
  perform public.admin_partner_set_limits(pid, null, now() + interval '1 day');
  perform public.partner_redeem(a, 'LIMIT1');

  assert not public.admin_partner_set_limits(gen_random_uuid(), 1, null), 'unknown partner is false';
end $$;

select pass('all assertions in this file passed');
select * from finish();
rollback;
