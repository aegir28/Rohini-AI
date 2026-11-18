-- Replaces the "pay per lead" framing with a flat-subscription business model: a hospital, clinic or doctor
-- pays a monthly fee for the AI pre-triage tools (the already-live Health Book and Doctor Share Link), not a
-- fee per patient referred. This is a deliberate legal and trust choice: a per-patient charge reads as the
-- "cut practice" the NMC's Code of Medical Ethics prohibits, and a hospital has no way to verify a lead count
-- it is billed on. A flat subscription has neither problem — there is nothing to dispute, and nothing that
-- resembles a referral commission.
--   * subscription_tier/monthly_price_inr/subscription_status/trial_ends_at describe the paid relationship.
--     Every new partner starts on a 60-day free trial, never billed, never "featured" (ranking first in
--     nearby-care is a Hospital-tier perk bundled into the subscription, not sold on its own).
--   * `featured` is no longer set directly by an administrator: it is now a *consequence* of being on the
--     Hospital tier with an active subscription, kept in sync by admin_partner_set_subscription.
--   * partner_leads (viewed/called/directions/booked) stays exactly as it was: it is not a billing signal any
--     more, just the usage evidence behind the ROI dashboard a partner sees before they ever pay.
-- Rollback: supabase/rollback/20261119000001_partner_subscriptions.down.sql.

alter table public.partners
  add column subscription_tier   text check (subscription_tier is null or subscription_tier in ('solo_doctor', 'clinic', 'hospital')),
  add column monthly_price_inr   integer check (monthly_price_inr is null or monthly_price_inr >= 0),
  add column subscription_status text not null default 'trial' check (subscription_status in ('trial', 'active', 'cancelled')),
  add column trial_ends_at       timestamptz;

-- Backfill: every partner that already existed becomes a trial on a tier inferred from its kind, starting
-- today, with no price set yet (nothing was ever billed under the old model, so there is nothing to carry over).
update public.partners
   set subscription_tier = case when kind in ('hospital', 'lab') then 'hospital' when kind = 'clinic' then 'clinic' else 'solo_doctor' end,
       trial_ends_at = now() + interval '60 days'
 where subscription_tier is null;

-- ── administration: create now opens a trial, never a billed or featured partner ────────────────
drop function if exists public.admin_partner_create(
  text, text, integer, uuid, text, text, double precision, double precision, text, text, text, boolean
);

create or replace function public.admin_partner_create(
  p_code text, p_label text, p_bonus_credits integer, p_created_by uuid,
  p_kind text default 'hospital', p_city text default null, p_lat double precision default null,
  p_lng double precision default null, p_specialty text default null, p_phone text default null,
  p_booking_url text default null, p_subscription_tier text default 'solo_doctor', p_trial_days integer default 60
)
returns table (
  id uuid, code text, label text, bonus_credits integer, active boolean, created_at timestamptz, redemptions bigint,
  subscription_tier text, subscription_status text, monthly_price_inr integer, trial_ends_at timestamptz, featured boolean
)
language sql security definer set search_path = '' as $$
  insert into public.partners (
    code, label, bonus_credits, created_by, kind, city, lat, lng, specialty, phone, booking_url,
    subscription_tier, subscription_status, trial_ends_at, featured
  )
  values (
    upper(trim(p_code)), p_label, p_bonus_credits, p_created_by, p_kind, p_city, p_lat, p_lng, p_specialty, p_phone, p_booking_url,
    p_subscription_tier, 'trial', now() + make_interval(days => greatest(p_trial_days, 0)), false
  )
  returning id, code, label, bonus_credits, active, created_at, 0::bigint,
            subscription_tier, subscription_status, monthly_price_inr, trial_ends_at, featured
$$;

-- Moves a partner onto (or off) a paid tier. `featured` is never set directly — it follows from the tier and
-- status, so a cancelled or non-Hospital-tier partner can never keep top ranking by accident.
create or replace function public.admin_partner_set_subscription(
  p_partner_id uuid, p_tier text, p_monthly_price_inr integer, p_status text default 'active'
)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if p_tier not in ('solo_doctor', 'clinic', 'hospital') then
    raise exception 'partner_subscription_invalid_tier' using errcode = 'PT004';
  end if;
  if p_status not in ('trial', 'active', 'cancelled') then
    raise exception 'partner_subscription_invalid_status' using errcode = 'PT005';
  end if;
  update public.partners
     set subscription_tier = p_tier,
         monthly_price_inr = p_monthly_price_inr,
         subscription_status = p_status,
         trial_ends_at = case when p_status = 'trial' then now() + interval '60 days' else null end,
         featured = (p_tier = 'hospital' and p_status = 'active')
   where id = p_partner_id;
  return found;
end $$;

-- admin_partner_list / admin_partner_leads_summary now also carry the subscription columns.
drop function if exists public.admin_partner_list();

create or replace function public.admin_partner_list()
returns table (
  id uuid, code text, label text, bonus_credits integer, active boolean, created_at timestamptz, redemptions bigint,
  subscription_tier text, subscription_status text, monthly_price_inr integer, trial_ends_at timestamptz, featured boolean
)
language sql stable security definer set search_path = '' as $$
  select p.id, p.code, p.label, p.bonus_credits, p.active, p.created_at, count(r.owner_user_id) as redemptions,
         p.subscription_tier, p.subscription_status, p.monthly_price_inr, p.trial_ends_at, p.featured
    from public.partners p
    left join public.partner_redemptions r on r.partner_id = p.id
   group by p.id
   order by p.created_at desc
$$;

drop function if exists public.admin_partner_leads_summary();

create or replace function public.admin_partner_leads_summary()
returns table (
  partner_id uuid, code text, label text, featured boolean,
  subscription_tier text, subscription_status text, monthly_price_inr integer,
  viewed bigint, called bigint, directions bigint, booked bigint
)
language sql stable security definer set search_path = '' as $$
  select p.id, p.code, p.label, p.featured, p.subscription_tier, p.subscription_status, p.monthly_price_inr,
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
  public.admin_partner_create(text, text, integer, uuid, text, text, double precision, double precision, text, text, text, text, integer),
  public.admin_partner_set_subscription(uuid, text, integer, text),
  public.admin_partner_list(),
  public.admin_partner_leads_summary()
  from public, anon, authenticated, service_role;
grant execute on function
  public.admin_partner_create(text, text, integer, uuid, text, text, double precision, double precision, text, text, text, text, integer),
  public.admin_partner_set_subscription(uuid, text, integer, text),
  public.admin_partner_list(),
  public.admin_partner_leads_summary()
  to app_system;
