-- Undo 20261127000004_nearby_distance_only.sql: back to the 20261121000001 body (paid ranking returns; only run this if the founder says so).
create or replace function public.partners_nearby(
  p_lat double precision, p_lng double precision, p_radius_km double precision default 25, p_limit integer default 10
)
returns table (
  id uuid, code text, label text, kind text, city text, specialty text, phone text, booking_url text,
  featured boolean, distance_km double precision
)
language sql stable security definer set search_path = '' as $$
  select d.id, d.code, d.label, d.kind, d.city, d.specialty, d.phone, d.booking_url, d.featured, d.distance_km
    from (
      select p.id, p.code, p.label, p.kind, p.city, p.specialty, p.phone, p.booking_url, p.featured,
             6371 * acos(least(1.0, greatest(-1.0,
               cos(radians(p_lat)) * cos(radians(p.lat)) * cos(radians(p.lng) - radians(p_lng))
               + sin(radians(p_lat)) * sin(radians(p.lat))
             ))) as distance_km
        from public.partners p
       where p.active and p.hidden_at is null and p.lat is not null and p.lng is not null
         and (p.phone is null or p.phone_verified_at is not null)
    ) d
   where d.distance_km <= least(greatest(p_radius_km, 1), 200)
   order by d.featured desc, d.distance_km asc
   limit least(greatest(p_limit, 1), 50)
$$;
