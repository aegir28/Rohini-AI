-- Rollback for 20261119000001_partner_subscriptions.sql.

drop function if exists public.admin_partner_create(
  text, text, integer, uuid, text, text, double precision, double precision, text, text, text, text, integer
);
drop function if exists public.admin_partner_set_subscription(uuid, text, integer, text);
drop function if exists public.admin_partner_list();
drop function if exists public.admin_partner_leads_summary();

-- Restore the 20261118000001 shapes.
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

create or replace function public.admin_partner_list()
returns table (id uuid, code text, label text, bonus_credits integer, active boolean, created_at timestamptz, redemptions bigint)
language sql stable security definer set search_path = '' as $$
  select p.id, p.code, p.label, p.bonus_credits, p.active, p.created_at, count(r.owner_user_id) as redemptions
    from public.partners p
    left join public.partner_redemptions r on r.partner_id = p.id
   group by p.id
   order by p.created_at desc
$$;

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

revoke all on function
  public.admin_partner_create(text, text, integer, uuid, text, text, double precision, double precision, text, text, text, boolean),
  public.admin_partner_list(),
  public.admin_partner_leads_summary()
  from public, anon, authenticated, service_role;
grant execute on function
  public.admin_partner_create(text, text, integer, uuid, text, text, double precision, double precision, text, text, text, boolean),
  public.admin_partner_list(),
  public.admin_partner_leads_summary()
  to app_system;

alter table public.partners
  drop column if exists trial_ends_at,
  drop column if exists subscription_status,
  drop column if exists monthly_price_inr,
  drop column if exists subscription_tier;
