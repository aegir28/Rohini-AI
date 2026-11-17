-- Rollback for 20261118000001_partner_discovery.sql.

drop function if exists public.admin_partner_create(
  text, text, integer, uuid, text, text, double precision, double precision, text, text, text, boolean
);
drop function if exists public.admin_partner_leads_summary();
drop function if exists public.partner_lead_record(uuid, uuid, text);
drop function if exists public.partners_nearby(double precision, double precision, double precision, integer);

-- Restore the pre-discovery admin_partner_create (the 20261117000001 shape).
create or replace function public.admin_partner_create(p_code text, p_label text, p_bonus_credits integer, p_created_by uuid)
returns table (id uuid, code text, label text, bonus_credits integer, active boolean, created_at timestamptz, redemptions bigint)
language sql security definer set search_path = '' as $$
  insert into public.partners (code, label, bonus_credits, created_by)
  values (upper(trim(p_code)), p_label, p_bonus_credits, p_created_by)
  returning id, code, label, bonus_credits, active, created_at, 0::bigint
$$;
revoke all on function public.admin_partner_create(text, text, integer, uuid) from public, anon, authenticated, service_role;
grant execute on function public.admin_partner_create(text, text, integer, uuid) to app_system;

drop table if exists public.partner_leads;

alter table public.partners
  drop constraint if exists partners_location_both_or_neither,
  drop column if exists featured,
  drop column if exists booking_url,
  drop column if exists phone,
  drop column if exists specialty,
  drop column if exists lng,
  drop column if exists lat,
  drop column if exists city,
  drop column if exists kind;
