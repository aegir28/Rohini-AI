-- The doctor side of a partner tie-up: a clinic's own workspace inside the app, and a one-time 30-day trial.
--   * TRIAL: every partner opens on a 30-day free trial, once. admin_partner_set_subscription can no longer put a
--     partner back on a trial (a partner that has paid, or cancelled, never gets a second free period).
--   * partner_members: which signed-in accounts belong to which partner (a doctor's or clinic's own login). Added by
--     an administrator, by email; nobody can add themselves.
--   * case_share_links.partner_id: a patient can SEND a finished case to a clinic (from the clinic's QR code). It is a
--     share link with no token anyone holds: only that clinic's members can open it, from their inbox. It never shows
--     in the patient's own list of links.
--   * clinic_* functions: everything a clinic member does runs as themselves (auth.uid()), and only for a partner
--     they belong to; a non-member always gets zero rows, never an error that says the partner exists.
-- Rollback: supabase/rollback/20261120000001_clinic_workspace.down.sql.

alter table public.case_share_links
  add column partner_id uuid references public.partners (id) on delete cascade;
create unique index case_share_links_partner_run_uidx
  on public.case_share_links (partner_id, run_id)
  where partner_id is not null and revoked_at is null;
create index case_share_links_partner_idx on public.case_share_links (partner_id, created_at desc)
  where partner_id is not null;

create table public.partner_members (
  partner_id uuid not null references public.partners (id) on delete cascade,
  user_id    uuid not null references auth.users (id) on delete cascade,
  created_at timestamptz not null default now(),
  primary key (partner_id, user_id)
);
create index partner_members_user_idx on public.partner_members (user_id);
alter table public.partner_members enable row level security;
alter table public.partner_members force row level security;
revoke all on public.partner_members from public, anon, authenticated, service_role;

-- A patient's own list of links no longer includes the ones they sent to a clinic.
create or replace function public.case_share_list()
returns table (
  id uuid, case_id uuid, run_id uuid, note text, created_at timestamptz, expires_at timestamptz,
  revoked_at timestamptz, max_views integer, view_count integer, last_viewed_at timestamptz
)
language sql stable security definer set search_path = '' as $$
  select l.id, l.case_id, l.run_id, l.note, l.created_at, l.expires_at, l.revoked_at, l.max_views, l.view_count, l.last_viewed_at
    from public.case_share_links l
   where l.owner_user_id = auth.uid() and l.partner_id is null
   order by l.created_at desc
   limit 100
$$;

-- ── the one-time 30-day trial ──────────────────────────────────────────────────────────────────
drop function if exists public.admin_partner_create(
  text, text, integer, uuid, text, text, double precision, double precision, text, text, text, text, integer
);

create or replace function public.admin_partner_create(
  p_code text, p_label text, p_bonus_credits integer, p_created_by uuid,
  p_kind text default 'hospital', p_city text default null, p_lat double precision default null,
  p_lng double precision default null, p_specialty text default null, p_phone text default null,
  p_booking_url text default null, p_subscription_tier text default 'solo_doctor', p_trial_days integer default 30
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
  -- Every partner already opened on its one trial, at creation. There is no way back onto one.
  if p_status = 'trial' then
    raise exception 'partner_trial_already_used' using errcode = 'PT006';
  end if;
  update public.partners
     set subscription_tier = p_tier,
         monthly_price_inr = p_monthly_price_inr,
         subscription_status = p_status,
         trial_ends_at = null,
         featured = (p_tier = 'hospital' and p_status = 'active')
   where id = p_partner_id;
  return found;
end $$;

-- ── administration: a clinic's own login ───────────────────────────────────────────────────────
create or replace function public.admin_partner_member_add(p_partner_id uuid, p_email text)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  v_user uuid;
begin
  select u.id into v_user from auth.users u where lower(u.email) = lower(trim(p_email)) limit 1;
  if v_user is null or not exists (select 1 from public.partners p where p.id = p_partner_id) then
    return false;
  end if;
  insert into public.partner_members (partner_id, user_id) values (p_partner_id, v_user)
  on conflict do nothing;
  return true;
end $$;

-- ── what a clinic member does, as themselves ───────────────────────────────────────────────────
-- A partner takes cases only while it is switched on and either paid up or inside its trial.
create or replace function public.clinic_accepting(p_partner_id uuid)
returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from public.partners p
     where p.id = p_partner_id and p.active
       and (p.subscription_status = 'active'
            or (p.subscription_status = 'trial' and p.trial_ends_at > now()))
  )
$$;

create or replace function public.clinic_is_member(p_partner_id uuid)
returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from public.partner_members m where m.partner_id = p_partner_id and m.user_id = auth.uid()
  )
$$;

create or replace function public.clinic_my()
returns table (
  id uuid, code text, label text, kind text, subscription_tier text, subscription_status text,
  monthly_price_inr integer, trial_ends_at timestamptz, accepting boolean
)
language sql stable security definer set search_path = '' as $$
  select p.id, p.code, p.label, p.kind, p.subscription_tier, p.subscription_status, p.monthly_price_inr,
         p.trial_ends_at, public.clinic_accepting(p.id)
    from public.partner_members m
    join public.partners p on p.id = m.partner_id
   where m.user_id = auth.uid() and p.active
   order by p.label
$$;

-- What a patient sees after scanning a clinic's QR code: the clinic's name, only while it is taking cases.
create or replace function public.clinic_lookup(p_code text)
returns table (label text, kind text, city text)
language sql stable security definer set search_path = '' as $$
  select p.label, p.kind, p.city
    from public.partners p
   where p.code = upper(trim(p_code)) and public.clinic_accepting(p.id) and auth.uid() is not null
$$;

-- Sends one of the signed-in person's OWN finished cases to a clinic. Returns false (never an error) when the clinic
-- is not taking cases, so a stale QR code reveals nothing about why. Sending the same run twice is a no-op.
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
  -- A random token nobody ever sees: only the hash is stored, so this link can never be opened from outside.
  v_token := translate(encode(extensions.gen_random_bytes(32), 'base64'), '+/=', '-_');
  insert into public.case_share_links (owner_user_id, case_id, run_id, token_hash, expires_at, partner_id)
  values (v_owner, p_case_id, p_run_id, encode(sha256(convert_to(v_token, 'utf8')), 'hex'), now() + interval '60 days', v_partner)
  on conflict (partner_id, run_id) where partner_id is not null and revoked_at is null do nothing;
  return true;
end $$;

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

create or replace function public.clinic_inbox_open(p_partner_id uuid, p_link_id uuid)
returns table (case_report jsonb)
language plpgsql security definer set search_path = '' as $$
declare
  v_run uuid;
begin
  if not public.clinic_is_member(p_partner_id) then
    return;
  end if;
  update public.case_share_links l
     set view_count = l.view_count + 1, last_viewed_at = now()
   where l.id = p_link_id and l.partner_id = p_partner_id and l.revoked_at is null and l.expires_at > now()
  returning l.run_id into v_run;
  if not found then
    return;
  end if;
  return query
    select a.payload from public.analysis_artifacts a where a.run_id = v_run and a.kind = 'case_report' limit 1;
end $$;

-- The clinic's own numbers. `estimated_minutes_saved` is an ESTIMATE (about 2 minutes of history-taking per case a
-- doctor opened), labelled as one everywhere it is shown; it is never a measurement and never a promise.
create or replace function public.clinic_stats(p_partner_id uuid, p_days integer default 30)
returns table (
  received bigint, opened bigint, estimated_minutes_saved bigint,
  nearby_viewed bigint, nearby_called bigint, nearby_directions bigint, nearby_booked bigint
)
language sql stable security definer set search_path = '' as $$
  with win as (select now() - make_interval(days => greatest(1, least(coalesce(p_days, 30), 365))) as since),
       cases as (
         select count(*) as received, count(*) filter (where l.view_count > 0) as opened
           from public.case_share_links l, win
          where l.partner_id = p_partner_id and l.created_at >= win.since
       ),
       taps as (
         select count(*) filter (where t.action = 'viewed') as v, count(*) filter (where t.action = 'called') as c,
                count(*) filter (where t.action = 'directions') as d, count(*) filter (where t.action = 'booked') as b
           from public.partner_leads t, win
          where t.partner_id = p_partner_id and t.created_at >= win.since
       )
  select cases.received, cases.opened, cases.opened * 2, taps.v, taps.c, taps.d, taps.b
    from cases, taps
   where public.clinic_is_member(p_partner_id)
$$;

revoke all on function
  public.admin_partner_create(text, text, integer, uuid, text, text, double precision, double precision, text, text, text, text, integer),
  public.admin_partner_set_subscription(uuid, text, integer, text),
  public.admin_partner_member_add(uuid, text)
  from public, anon, authenticated, service_role;
grant execute on function
  public.admin_partner_create(text, text, integer, uuid, text, text, double precision, double precision, text, text, text, text, integer),
  public.admin_partner_set_subscription(uuid, text, integer, text),
  public.admin_partner_member_add(uuid, text)
  to app_system;

revoke all on function
  public.clinic_accepting(uuid), public.clinic_is_member(uuid), public.clinic_my(), public.clinic_lookup(text),
  public.clinic_send_case(text, uuid, uuid), public.clinic_inbox(uuid), public.clinic_inbox_open(uuid, uuid),
  public.clinic_stats(uuid, integer)
  from public, anon, authenticated, service_role;
grant execute on function
  public.clinic_my(), public.clinic_lookup(text), public.clinic_send_case(text, uuid, uuid),
  public.clinic_inbox(uuid), public.clinic_inbox_open(uuid, uuid), public.clinic_stats(uuid, integer)
  to authenticated;
-- clinic_accepting / clinic_is_member are internal helpers, called only from inside the functions above.
