-- Run against a local database with migrations applied; everything runs in one transaction that is rolled back.
-- Searching by city shows exactly what "near you" shows: active, not hidden, placed, phone verified (when given).
begin;
create extension if not exists pgtap with schema extensions;
select plan(1);
do $$
declare
  admin uuid; ok1 uuid; ok2 uuid; hid uuid; unv uuid; off uuid; nomap uuid; n integer; r record;
begin
  insert into auth.users (id, email) values (gen_random_uuid(), 'city-admin@example.com') returning id into admin;
  select id into ok1 from public.admin_partner_create('CITYOK01', 'Heart Care', 0, admin, 'clinic', ' Indore ', 22.72, 75.86, 'Cardiology', null, null);
  select id into ok2 from public.admin_partner_create('CITYOK02', 'Family Doc', 0, admin, 'doctor', 'indore', 22.70, 75.80, 'General Physician', '+919800011199', null);
  perform public.admin_partner_set_phone_verified(ok2, true);
  select id into hid from public.admin_partner_create('CITYHID1', 'Hidden', 0, admin, 'clinic', 'Indore', 22.7, 75.8, null, null, null);
  update public.partners set hidden_at = now() where id = hid;
  select id into unv from public.admin_partner_create('CITYUNV1', 'Unverified phone', 0, admin, 'clinic', 'Indore', 22.7, 75.8, null, '+919800011177', null);
  select id into off from public.admin_partner_create('CITYOFF1', 'Switched off', 0, admin, 'clinic', 'Indore', 22.7, 75.8, null, null, null);
  perform public.admin_partner_set_active(off, false);
  select id into nomap from public.admin_partner_create('CITYMAP1', 'Not on the map', 0, admin, 'clinic', 'Indore', null, null, null, null, null);

  select count(*) into n from public.partners_in_city('INDORE', 50); assert n = 2, format('two listed in Indore, got %s', n);
  select count(*) into n from public.partners_in_city('  indore', 50) where id in (ok1, ok2); assert n = 2, 'case and spaces do not matter';
  select count(*) into n from public.partners_in_city('Indore', 50) where id in (hid, unv, off, nomap); assert n = 0, 'unlisted never shown';
  select count(*) into n from public.partners_in_city('Bhopal', 50); assert n = 0;
  -- The same two as "near you" around Indore.
  select count(*) into n from public.partners_nearby(22.71, 75.83, 50, 50) where id in (ok1, ok2, hid, unv, off, nomap); assert n = 2, 'same list as nearby';

  select * into r from public.partner_cities() where lower(city) = 'indore';
  assert r.partners = 2, 'Indore counted once, listed partners only';
  select count(*) into n from public.partner_cities() where lower(city) = 'indore'; assert n = 1, 'one row per city';

  assert not has_function_privilege('authenticated', 'public.partners_in_city(text, integer)', 'execute');
  assert not has_function_privilege('anon', 'public.partner_cities()', 'execute');
  raise notice 'PARTNERS BY CITY OK';
end $$;
select pass('city search lists exactly the partners that nearby lists');
select * from finish();
rollback;
