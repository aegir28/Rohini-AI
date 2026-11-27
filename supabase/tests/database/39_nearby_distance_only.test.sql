-- Visit Flow v2, part 4: "near you" orders by distance only; the paid flag no longer ranks or is returned as true.
-- Run against a local database with migrations applied; it ends in a deliberate exception so nothing is kept.
do $$
declare
  u uuid; near_id uuid; far_id uuid; r record; n integer; first_id uuid;
begin
  insert into auth.users (id, email) values (gen_random_uuid(), 'nearby@example.com') returning id into u;
  -- a paid hospital-tier partner that is FARTHER, and a plain clinic that is NEARER
  select c.id into far_id from public.admin_partner_create('FARPAID', 'Far Paid Hospital', 0, u, 'hospital', 'Indore', 22.80, 75.90, null, null, null, 'hospital', 30) c;
  select c.id into near_id from public.admin_partner_create('NEARFREE', 'Near Clinic', 0, u, 'clinic', 'Indore', 22.7200, 75.8600, null, null, null, 'clinic', 30) c;
  assert public.admin_partner_set_subscription(far_id, 'hospital', 5000, 'active');
  assert (select featured from public.partners where id = far_id), 'the column is still kept and still set by the old rule';
  select id into first_id from public.partners_nearby(22.72, 75.86, 50, 10) where id in (far_id, near_id) order by distance_km limit 1;
  assert first_id = near_id;
  select id into first_id from public.partners_nearby(22.72, 75.86, 50, 10) limit 1;
  assert first_id = near_id, 'the nearest comes first although the other pays';
  select count(*) into n from public.partners_nearby(22.72, 75.86, 50, 10) where featured; assert n = 0, 'no partner is returned as featured';
  select count(*) into n from public.partners_nearby(22.72, 75.86, 50, 10) where id in (far_id, near_id); assert n = 2;
  -- ordered by distance, ascending
  assert (select bool_and(d >= prev) from (select distance_km as d, lag(distance_km, 1, 0) over (order by ord) as prev
            from (select distance_km, row_number() over () as ord from public.partners_nearby(22.72, 75.86, 50, 10)) z) y), 'ascending distance';
  select count(*) into n from information_schema.routine_privileges
   where routine_name = 'partners_nearby' and grantee in ('authenticated', 'anon', 'public'); assert n = 0, 'grants unchanged: system path only';
  raise notice 'NEARBY DISTANCE ONLY OK';
  raise exception 'rollback the test data' using errcode = 'P0001';
end $$;
