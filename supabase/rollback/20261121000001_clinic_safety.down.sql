-- Rollback for 20261121000001_clinic_safety.sql.

drop function if exists public.partner_report_record(uuid, uuid, text);
drop function if exists public.admin_partner_clear_reports(uuid);
drop function if exists public.admin_partner_set_phone_verified(uuid, boolean);

-- Restore the 20261120000001 shapes.
drop function if exists public.clinic_send_case(text, uuid, uuid, boolean, text);
create or replace function public.clinic_send_case(p_code text, p_case_id uuid, p_run_id uuid)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  v_owner uuid := auth.uid();
  v_partner uuid;
  v_token text;
begin
  if v_owner is null then
    raise exception 'not signed in' using errcode = '28000';
  end if;
  if not exists (
    select 1 from public.workflow_runs r
     where r.id = p_run_id and r.case_id = p_case_id and r.owner_user_id = v_owner and r.status in ('complete', 'partial')
  ) or not exists (
    select 1 from public.analysis_artifacts a where a.run_id = p_run_id and a.kind = 'case_report'
  ) then
    raise exception 'run_not_shareable' using errcode = 'CS001';
  end if;
  select p.id into v_partner from public.partners p where p.code = upper(trim(p_code));
  if v_partner is null or not public.clinic_accepting(v_partner) then
    return false;
  end if;
  v_token := translate(encode(extensions.gen_random_bytes(32), 'base64'), '+/=', '-_');
  insert into public.case_share_links (owner_user_id, case_id, run_id, token_hash, expires_at, partner_id)
  values (v_owner, p_case_id, p_run_id, encode(sha256(convert_to(v_token, 'utf8')), 'hex'), now() + interval '60 days', v_partner)
  on conflict (partner_id, run_id) where partner_id is not null and revoked_at is null do nothing;
  return true;
end $$;

drop function if exists public.clinic_inbox(uuid);
create or replace function public.clinic_inbox(p_partner_id uuid)
returns table (id uuid, received_at timestamptz, opened boolean, last_opened_at timestamptz)
language sql stable security definer set search_path = '' as $$
  select l.id, l.created_at, l.view_count > 0, l.last_viewed_at
    from public.case_share_links l
   where l.partner_id = p_partner_id and public.clinic_is_member(p_partner_id)
     and l.revoked_at is null and l.expires_at > now()
   order by l.created_at desc
   limit 100
$$;
revoke all on function public.clinic_send_case(text, uuid, uuid), public.clinic_inbox(uuid)
  from public, anon, authenticated, service_role;
grant execute on function public.clinic_send_case(text, uuid, uuid), public.clinic_inbox(uuid) to authenticated;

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
revoke all on function public.admin_partner_list() from public, anon, authenticated, service_role;
grant execute on function public.admin_partner_list() to app_system;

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

drop table if exists public.partner_reports;
alter table public.case_share_links drop column if exists consent_at;
alter table public.partners drop column if exists phone_verified_at, drop column if exists hidden_at;
