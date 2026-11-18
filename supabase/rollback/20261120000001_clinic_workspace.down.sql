-- Rollback for 20261120000001_clinic_workspace.sql.

drop function if exists public.clinic_stats(uuid, integer);
drop function if exists public.clinic_inbox_open(uuid, uuid);
drop function if exists public.clinic_inbox(uuid);
drop function if exists public.clinic_send_case(text, uuid, uuid);
drop function if exists public.clinic_lookup(text);
drop function if exists public.clinic_my();
drop function if exists public.clinic_is_member(uuid);
drop function if exists public.clinic_accepting(uuid);
drop function if exists public.admin_partner_member_add(uuid, text);

-- Restore the 20261119000001 shapes (60-day trial default; a trial may be set again).
drop function if exists public.admin_partner_create(
  text, text, integer, uuid, text, text, double precision, double precision, text, text, text, text, integer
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
     set subscription_tier = p_tier, monthly_price_inr = p_monthly_price_inr, subscription_status = p_status,
         trial_ends_at = case when p_status = 'trial' then now() + interval '60 days' else null end,
         featured = (p_tier = 'hospital' and p_status = 'active')
   where id = p_partner_id;
  return found;
end $$;
revoke all on function
  public.admin_partner_create(text, text, integer, uuid, text, text, double precision, double precision, text, text, text, text, integer),
  public.admin_partner_set_subscription(uuid, text, integer, text)
  from public, anon, authenticated, service_role;
grant execute on function
  public.admin_partner_create(text, text, integer, uuid, text, text, double precision, double precision, text, text, text, text, integer),
  public.admin_partner_set_subscription(uuid, text, integer, text)
  to app_system;

-- The patient's own list again includes every link.
create or replace function public.case_share_list()
returns table (
  id uuid, case_id uuid, run_id uuid, note text, created_at timestamptz, expires_at timestamptz,
  revoked_at timestamptz, max_views integer, view_count integer, last_viewed_at timestamptz
)
language sql stable security definer set search_path = '' as $$
  select l.id, l.case_id, l.run_id, l.note, l.created_at, l.expires_at, l.revoked_at, l.max_views, l.view_count, l.last_viewed_at
    from public.case_share_links l
   where l.owner_user_id = auth.uid()
   order by l.created_at desc
   limit 100
$$;

drop table if exists public.partner_members;
drop index if exists public.case_share_links_partner_idx;
drop index if exists public.case_share_links_partner_run_uidx;
-- (Clinic links are deleted first: their partner_id column goes away with this migration.)
delete from public.case_share_links where partner_id is not null;
alter table public.case_share_links drop column if exists partner_id;
