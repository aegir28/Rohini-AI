-- Patient-side safety for the partner directory and the clinic inbox, so a tie-up never becomes a complaint
-- against Rohini AI, and a patient sending health information is asked first.
--   * REPORTS: a patient can report a listing (no answer, wrong details, closed, other). One report per account per
--     partner (a second one replaces the first). Three different accounts reporting inside 30 days hides the partner
--     from "near you" until an administrator has looked and cleared it; the partner's subscription is untouched.
--   * VERIFIED PHONE: a partner with a phone number is listed only once an administrator has confirmed that number
--     answers. A partner with no phone (booking link only) is unaffected.
--   * CONSENT: sending a case to a clinic now requires the patient's explicit consent, recorded with a timestamp on the
--     link (DPDP Act 2023: health data goes to a third party only with clear consent).
--   * PATIENT LABEL: the patient may add a name or phone ending so reception can match a case to the person at the
--     desk. It is whatever they choose to type, never read from their account.
-- Rollback: supabase/rollback/20261121000001_clinic_safety.down.sql.

alter table public.partners
  add column hidden_at         timestamptz,
  add column phone_verified_at timestamptz;

alter table public.case_share_links add column consent_at timestamptz;

create table public.partner_reports (
  partner_id    uuid not null references public.partners (id) on delete cascade,
  owner_user_id uuid not null references auth.users (id) on delete cascade,
  reason        text not null check (reason in ('no_answer', 'wrong_info', 'closed', 'other')),
  created_at    timestamptz not null default now(),
  primary key (partner_id, owner_user_id)
);
create index partner_reports_partner_idx on public.partner_reports (partner_id, created_at desc);
alter table public.partner_reports enable row level security;
alter table public.partner_reports force row level security;
revoke all on public.partner_reports from public, anon, authenticated, service_role;

-- A report from a signed-in account. false (never an error) for a partner that is not listed. Hides the partner once
-- three different accounts have reported it within 30 days.
create or replace function public.partner_report_record(p_owner uuid, p_partner_id uuid, p_reason text)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  v_recent integer;
begin
  if p_reason not in ('no_answer', 'wrong_info', 'closed', 'other') then
    raise exception 'partner_report_invalid_reason' using errcode = 'PT007';
  end if;
  if not exists (select 1 from public.partners p where p.id = p_partner_id and p.active) then
    return false;
  end if;
  insert into public.partner_reports (partner_id, owner_user_id, reason) values (p_partner_id, p_owner, p_reason)
  on conflict (partner_id, owner_user_id) do update set reason = excluded.reason, created_at = now();
  select count(*) into v_recent from public.partner_reports r
   where r.partner_id = p_partner_id and r.created_at > now() - interval '30 days';
  if v_recent >= 3 then
    update public.partners set hidden_at = coalesce(hidden_at, now()) where id = p_partner_id;
  end if;
  return true;
end $$;

create or replace function public.admin_partner_clear_reports(p_partner_id uuid)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  delete from public.partner_reports where partner_id = p_partner_id;
  update public.partners set hidden_at = null where id = p_partner_id;
  return found;
end $$;

create or replace function public.admin_partner_set_phone_verified(p_partner_id uuid, p_verified boolean)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  update public.partners set phone_verified_at = case when p_verified then now() else null end where id = p_partner_id;
  return found;
end $$;

-- "Near you" lists only partners that are switched on, not hidden by reports, and (when they give a phone number)
-- whose number an administrator has confirmed.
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

-- The administrator's list now shows what needs a look: hidden partners, unverified phones, recent reports.
drop function if exists public.admin_partner_list();
create or replace function public.admin_partner_list()
returns table (
  id uuid, code text, label text, bonus_credits integer, active boolean, created_at timestamptz, redemptions bigint,
  subscription_tier text, subscription_status text, monthly_price_inr integer, trial_ends_at timestamptz, featured boolean,
  hidden boolean, phone_verified boolean, recent_reports bigint
)
language sql stable security definer set search_path = '' as $$
  select p.id, p.code, p.label, p.bonus_credits, p.active, p.created_at,
         (select count(*) from public.partner_redemptions r where r.partner_id = p.id),
         p.subscription_tier, p.subscription_status, p.monthly_price_inr, p.trial_ends_at, p.featured,
         p.hidden_at is not null, p.phone_verified_at is not null,
         (select count(*) from public.partner_reports x where x.partner_id = p.id and x.created_at > now() - interval '30 days')
    from public.partners p
   order by p.created_at desc
$$;

-- ── clinic inbox: consent and a patient-chosen label ───────────────────────────────────────────
drop function if exists public.clinic_send_case(text, uuid, uuid);
create or replace function public.clinic_send_case(
  p_code text, p_case_id uuid, p_run_id uuid, p_consent boolean, p_label text default null
)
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
  if p_consent is not true then
    raise exception 'consent_required' using errcode = 'PT008';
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
  insert into public.case_share_links (owner_user_id, case_id, run_id, token_hash, expires_at, partner_id, consent_at, note)
  values (
    v_owner, p_case_id, p_run_id, encode(sha256(convert_to(v_token, 'utf8')), 'hex'), now() + interval '60 days',
    v_partner, now(), nullif(left(trim(coalesce(p_label, '')), 80), '')
  )
  on conflict (partner_id, run_id) where partner_id is not null and revoked_at is null do nothing;
  return true;
end $$;

drop function if exists public.clinic_inbox(uuid);
create or replace function public.clinic_inbox(p_partner_id uuid)
returns table (id uuid, received_at timestamptz, opened boolean, last_opened_at timestamptz, patient_label text)
language sql stable security definer set search_path = '' as $$
  select l.id, l.created_at, l.view_count > 0, l.last_viewed_at, l.note
    from public.case_share_links l
   where l.partner_id = p_partner_id and public.clinic_is_member(p_partner_id)
     and l.revoked_at is null and l.expires_at > now()
   order by l.created_at desc
   limit 100
$$;

revoke all on function
  public.partner_report_record(uuid, uuid, text), public.admin_partner_clear_reports(uuid),
  public.admin_partner_set_phone_verified(uuid, boolean), public.admin_partner_list(),
  public.partners_nearby(double precision, double precision, double precision, integer)
  from public, anon, authenticated, service_role;
grant execute on function
  public.partner_report_record(uuid, uuid, text), public.admin_partner_clear_reports(uuid),
  public.admin_partner_set_phone_verified(uuid, boolean), public.admin_partner_list(),
  public.partners_nearby(double precision, double precision, double precision, integer)
  to app_system;

revoke all on function public.clinic_send_case(text, uuid, uuid, boolean, text), public.clinic_inbox(uuid)
  from public, anon, authenticated, service_role;
grant execute on function public.clinic_send_case(text, uuid, uuid, boolean, text), public.clinic_inbox(uuid)
  to authenticated;
