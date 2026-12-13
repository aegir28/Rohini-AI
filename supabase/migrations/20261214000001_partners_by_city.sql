-- Doctors near you without GPS: a person who cannot or will not share their location picks their city instead.
-- ADDITIVE: two new functions, nothing existing is edited. Rollback:
-- supabase/rollback/20261214000001_partners_by_city.down.sql.
--   * partner_cities: the cities that have at least one listed partner, so the picker never offers an empty city.
--   * partners_in_city: the listed partners of one city. "Listed" is exactly what partners_nearby shows (active, not
--     hidden by patient reports, placed on the map, phone verified when one is given): the two lists never disagree.
--   * Both are plain queries (no model, no AI usage) and run only on the backend's system role, like partners_nearby.

create or replace function public.partner_cities()
returns table (city text, partners bigint)
language sql stable security definer set search_path = '' as $$
  select min(btrim(p.city)), count(*)
    from public.partners p
   where p.active and p.hidden_at is null and p.lat is not null and p.lng is not null
     and (p.phone is null or p.phone_verified_at is not null)
     and p.city is not null and btrim(p.city) <> ''
   group by lower(btrim(p.city))
   order by count(*) desc, min(btrim(p.city))
   limit 100
$$;

create or replace function public.partners_in_city(p_city text, p_limit integer default 50)
returns table (
  id uuid, code text, label text, kind text, city text, specialty text, phone text, booking_url text,
  featured boolean, distance_km double precision
)
language sql stable security definer set search_path = '' as $$
  select p.id, p.code, p.label, p.kind, p.city, p.specialty, p.phone, p.booking_url, p.featured,
         0::double precision
    from public.partners p
   where p.active and p.hidden_at is null and p.lat is not null and p.lng is not null
     and (p.phone is null or p.phone_verified_at is not null)
     and lower(btrim(p.city)) = lower(btrim(p_city))
   order by p.featured desc, p.label
   limit least(greatest(p_limit, 1), 50)
$$;

revoke all on function public.partner_cities(), public.partners_in_city(text, integer)
  from public, anon, authenticated, service_role;
grant execute on function public.partner_cities(), public.partners_in_city(text, integer) to app_system;
