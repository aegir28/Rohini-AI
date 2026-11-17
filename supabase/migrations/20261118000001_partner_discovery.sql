-- Partner discovery and lead tracking: the monetizable half of the business layer. A hospital, clinic, lab or
-- doctor who ties up with us gets listed by location ("doctors and hospitals near you"); every tap on their
-- card (call, directions, booking) is a billable lead, and a `featured` partner ranks first (a paid placement,
-- like a sponsored listing). None of this touches a model: it is a plain nearest-match query, so it costs
-- nothing from the AI usage budget.
--   * partners gains location/contact/billing-relevant columns (additive; the existing code/bonus_credits
--     path is unchanged).
--   * partner_leads: one row per tap. Written only by the SECURITY DEFINER function below. Read back only in
--     aggregate, by the admin summary function, never per account: the partner is billed on a count, and never
--     learns which of their leads were which patient.
-- Rollback: supabase/rollback/20261118000001_partner_discovery.down.sql.

alter table public.partners
  add column kind         text not null default 'hospital' check (kind in ('hospital', 'clinic', 'lab', 'doctor')),
  add column city          text check (city is null or char_length(city) between 1 and 80),
  add column lat           double precision check (lat is null or lat between -90 and 90),
  add column lng           double precision check (lng is null or lng between -180 and 180),
  add column specialty     text check (specialty is null or char_length(specialty) between 1 and 80),
  add column phone         text check (phone is null or phone ~ '^\+?[0-9][0-9 -]{6,19}$'),
  add column booking_url   text check (booking_url is null or (char_length(booking_url) <= 500 and booking_url ~ '^https://')),
  add column featured      boolean not null default false,
  add constraint partners_location_both_or_neither check ((lat is null) = (lng is null));

create table public.partner_leads (
  id            uuid primary key default gen_random_uuid(),
  partner_id    uuid not null references public.partners (id) on delete cascade,
  owner_user_id uuid not null references auth.users (id) on delete cascade,
  action        text not null check (action in ('viewed', 'called', 'directions', 'booked')),
  created_at    timestamptz not null default now()
);
create index partner_leads_partner_idx on public.partner_leads (partner_id, created_at desc);

alter table public.partner_leads enable row level security;
alter table public.partner_leads force row level security;
revoke all on public.partner_leads from public, anon, authenticated, service_role;

-- ── discovery: nearest active partners, featured first, then by distance ───────────────────────
-- Plain-SQL haversine (no PostGIS dependency): good enough at city scale for "near you" ranking.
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
       where p.active and p.lat is not null and p.lng is not null
    ) d
   where d.distance_km <= least(greatest(p_radius_km, 1), 200)
   order by d.featured desc, d.distance_km asc
   limit least(greatest(p_limit, 1), 50)
$$;

-- Records one tap on a partner's card (a billable lead). Not idempotent by design: a second call, a
-- booking confirmation, is its own lead ("booked" after "called"). Never raises for an unknown or inactive
-- partner id — a stale card in an old screen just records nothing useful, no need for an error the UI must
-- show.
create or replace function public.partner_lead_record(p_owner uuid, p_partner_id uuid, p_action text)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if p_action not in ('viewed', 'called', 'directions', 'booked') then
    raise exception 'partner_lead_invalid_action' using errcode = 'PT003';
  end if;
  if not exists (select 1 from public.partners p where p.id = p_partner_id and p.active) then
    return false;
  end if;
  insert into public.partner_leads (partner_id, owner_user_id, action) values (p_partner_id, p_owner, p_action);
  return true;
end $$;

-- ── administration: create/list now carry location + billing fields; leads are aggregate-only ───
-- The old 4-argument form is dropped, not overloaded: a trailing-optional-parameter "create or replace" would
-- otherwise leave both signatures live, and a 4-argument call from older code would silently hit the old one
-- (old return shape, none of the new columns ever set).
drop function if exists public.admin_partner_create(text, text, integer, uuid);

create or replace function public.admin_partner_create(
  p_code text, p_label text, p_bonus_credits integer, p_created_by uuid,
  p_kind text default 'hospital', p_city text default null, p_lat double precision default null,
  p_lng double precision default null, p_specialty text default null, p_phone text default null,
  p_booking_url text default null, p_featured boolean default false
)
returns table (
  id uuid, code text, label text, bonus_credits integer, active boolean, created_at timestamptz, redemptions bigint
)
language sql security definer set search_path = '' as $$
  insert into public.partners (code, label, bonus_credits, created_by, kind, city, lat, lng, specialty, phone, booking_url, featured)
  values (upper(trim(p_code)), p_label, p_bonus_credits, p_created_by, p_kind, p_city, p_lat, p_lng, p_specialty, p_phone, p_booking_url, p_featured)
  returning id, code, label, bonus_credits, active, created_at, 0::bigint
$$;

-- One row per partner: its own lead counts by action, for the monthly bill/renewal pitch. No owner is ever
-- named; only counts.
create or replace function public.admin_partner_leads_summary()
returns table (
  partner_id uuid, code text, label text, featured boolean,
  viewed bigint, called bigint, directions bigint, booked bigint
)
language sql stable security definer set search_path = '' as $$
  select p.id, p.code, p.label, p.featured,
         count(*) filter (where l.action = 'viewed') as viewed,
         count(*) filter (where l.action = 'called') as called,
         count(*) filter (where l.action = 'directions') as directions,
         count(*) filter (where l.action = 'booked') as booked
    from public.partners p
    left join public.partner_leads l on l.partner_id = p.id
   group by p.id
   order by p.featured desc, p.label
$$;

revoke all on function public.partners_nearby(double precision, double precision, double precision, integer),
  public.partner_lead_record(uuid, uuid, text), public.admin_partner_leads_summary()
  from public, anon, authenticated, service_role;
grant execute on function public.partners_nearby(double precision, double precision, double precision, integer),
  public.partner_lead_record(uuid, uuid, text), public.admin_partner_leads_summary()
  to app_system;

revoke all on function public.admin_partner_create(
  text, text, integer, uuid, text, text, double precision, double precision, text, text, text, boolean
) from public, anon, authenticated, service_role;
grant execute on function public.admin_partner_create(
  text, text, integer, uuid, text, text, double precision, double precision, text, text, text, boolean
) to app_system;
