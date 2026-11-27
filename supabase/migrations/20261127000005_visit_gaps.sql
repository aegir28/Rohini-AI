-- Visit Flow v2, part 5 of 5: the gaps found after the first build.
--   1. A brief SNAPSHOT stored with the request: the clinic sees exactly what the patient saw when they asked. Deleted with the
--      request (on delete cascade), and removed when the share is revoked or the booking ends without a visit.
--   2. A clinic PROFILE (speciality, address, phone, languages, short description) that owners edit; patients see speciality and
--      address on the doctor list and the confirmed booking.
--   3. Notice PARAMS (clinic label and the slot instant, never a patient name or anything about health) stored with each notice so
--      the app can write the notice in the patient's language.
--   4. RESCHEDULE: one step "change time" for a waiting or confirmed booking at the same clinic.
-- Additive. Apply after 20261127000004. Rollback: supabase/rollback/20261127000005_visit_gaps.down.sql.

-- ── 1. brief snapshots ────────────────────────────────────────────────────────────────────────
create table public.visit_brief_snapshots (
  request_id uuid primary key references public.appointment_requests (id) on delete cascade,
  brief      jsonb not null check (jsonb_typeof(brief) = 'object' and pg_column_size(brief) < 65536),
  created_at timestamptz not null default now()
);
alter table public.visit_brief_snapshots enable row level security;
alter table public.visit_brief_snapshots force row level security;
revoke all on public.visit_brief_snapshots from public, anon, authenticated, service_role;

-- The patient stores the brief they were shown, once, for their own booking, only if they chose to share it.
create or replace function public.visit_brief_snapshot_set(p_booking uuid, p_brief jsonb)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then
    raise exception 'not signed in' using errcode = '28000';
  end if;
  if p_brief is null or jsonb_typeof(p_brief) <> 'object' then
    return false;
  end if;
  if not exists (select 1 from public.appointment_requests r
                  where r.id = p_booking and r.patient_user_id = auth.uid() and r.slot_start is not null and r.share_brief is true) then
    return false;
  end if;
  insert into public.visit_brief_snapshots (request_id, brief) values (p_booking, p_brief) on conflict (request_id) do nothing;
  return true;
end $$;

-- The clinic reads the snapshot: members only, only for a booking the patient shared the brief for, only while the share is
-- valid (not revoked, not expired) and the booking is alive or done. Anything else is NULL (the API answers 404).
-- p_record_view counts one "opened" on the share (the patient sees it in "Shared with doctors"); list cards do not count.
create or replace function public.visit_clinic_brief(p_partner_id uuid, p_booking uuid, p_record_view boolean default false)
returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  r public.appointment_requests%rowtype;
  v_brief jsonb;
begin
  if public.clinic_member_role(p_partner_id) is null then
    return null;
  end if;
  select * into r from public.appointment_requests
   where id = p_booking and partner_id = p_partner_id and slot_start is not null and share_brief is true
     and status in ('requested', 'proposed_other_time', 'confirmed', 'completed', 'no_show')
     and not (status in ('requested', 'proposed_other_time') and expires_at <= now());
  if not found or r.link_id is null then
    return null;
  end if;
  if not exists (select 1 from public.case_share_links l where l.id = r.link_id and l.revoked_at is null and l.expires_at > now()) then
    return null;
  end if;
  select s.brief into v_brief from public.visit_brief_snapshots s where s.request_id = r.id;
  if v_brief is null then
    return null;
  end if;
  if coalesce(p_record_view, false) then
    update public.case_share_links l set view_count = l.view_count + 1, last_viewed_at = now() where l.id = r.link_id;
  end if;
  return v_brief;
end $$;

-- The snapshot goes when the share is revoked (the helper every cancel, decline, expiry and revoke already calls) ...
create or replace function public.visit_revoke_link(p_link uuid) returns void
language sql security definer set search_path = '' as $$
  with revoked as (
    update public.case_share_links set revoked_at = now() where id = p_link and revoked_at is null returning id
  )
  delete from public.visit_brief_snapshots s using public.appointment_requests r
   where r.id = s.request_id and r.link_id = p_link
$$;

-- ... and when the booking ended without a visit, or the share the patient chose has run out (the daily housekeeping calls
-- this). The patient details of a booking that never became a visit follow the same retention rule as before.
create or replace function public.visit_details_purge(p_ended_days integer default 7, p_visit_days integer default 0)
returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_n integer;
  v_m integer := 0;
begin
  delete from public.visit_brief_snapshots s using public.appointment_requests r
   where r.id = s.request_id
     and (r.status in ('declined', 'cancelled_by_patient', 'cancelled_by_clinic', 'expired')
          or r.share_expires_at < now());  -- the patient chose how long the clinic may keep it: after that it is gone
  delete from public.appointment_patient_details d using public.appointment_requests r
   where r.id = d.request_id and r.status in ('declined', 'cancelled_by_patient', 'cancelled_by_clinic', 'expired')
     and r.decided_at < now() - make_interval(days => greatest(coalesce(p_ended_days, 7), 1));
  get diagnostics v_n = row_count;
  if coalesce(p_visit_days, 0) > 0 then
    delete from public.visit_brief_snapshots s using public.appointment_requests r
     where r.id = s.request_id and r.status in ('completed', 'no_show', 'confirmed')
       and r.slot_end < now() - make_interval(days => p_visit_days);
    delete from public.appointment_patient_details d using public.appointment_requests r
     where r.id = d.request_id and r.status in ('completed', 'no_show', 'confirmed')
       and r.slot_end < now() - make_interval(days => p_visit_days);
    get diagnostics v_m = row_count;
  end if;
  return v_n + v_m;
end $$;

-- ── 2. clinic profile ─────────────────────────────────────────────────────────────────────────
create table public.partner_profiles (
  partner_id  uuid primary key references public.partners (id) on delete cascade,
  speciality  text check (speciality is null or char_length(speciality) between 1 and 80),
  address     text check (address is null or char_length(address) between 1 and 200),
  phone       text check (phone is null or phone ~ '^\+?[0-9][0-9 -]{6,19}$'),
  languages   text[] not null default '{}' check (cardinality(languages) <= 8 and char_length(array_to_string(languages, ',')) <= 120),
  description text check (description is null or char_length(description) between 1 and 300),
  updated_at  timestamptz not null default now(),
  updated_by  uuid references auth.users (id) on delete set null
);
alter table public.partner_profiles enable row level security;
alter table public.partner_profiles force row level security;
revoke all on public.partner_profiles from public, anon, authenticated, service_role;

-- Any member may read; one row always (empty when nothing was set), nothing for a non-member.
create or replace function public.clinic_profile_get(p_partner_id uuid)
returns table (speciality text, address text, phone text, languages text[], description text)
language sql stable security definer set search_path = '' as $$
  select pr.speciality, pr.address, pr.phone, coalesce(pr.languages, '{}'::text[]), pr.description
    from (select 1) one
    left join public.partner_profiles pr on pr.partner_id = p_partner_id
   where public.clinic_member_role(p_partner_id) is not null
$$;

-- Owners only (a doctor or front-desk member gets clinic_owner_required; a non-member gets false). Replaces the whole profile:
-- an omitted (null) field clears it. Free text the clinic types; the screen says not to put health details in it.
create or replace function public.clinic_profile_set(
  p_partner_id uuid, p_speciality text, p_address text, p_phone text, p_languages text[], p_description text
) returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  v_role text := public.clinic_member_role(p_partner_id);
  v_sp text := nullif(trim(coalesce(p_speciality, '')), '');
  v_ad text := nullif(trim(coalesce(p_address, '')), '');
  v_ph text := nullif(trim(coalesce(p_phone, '')), '');
  v_ds text := nullif(trim(coalesce(p_description, '')), '');
  v_lg text[] := coalesce((select array_agg(distinct trim(x)) from unnest(coalesce(p_languages, '{}'::text[])) x where trim(x) <> ''), '{}'::text[]);
begin
  if v_role is null then
    return false;
  end if;
  if v_role <> 'owner' then
    raise exception 'clinic_owner_required' using errcode = 'VF050';
  end if;
  if (v_sp is not null and char_length(v_sp) > 80) or (v_ad is not null and char_length(v_ad) > 200)
     or (v_ph is not null and v_ph !~ '^\+?[0-9][0-9 -]{6,19}$') or (v_ds is not null and char_length(v_ds) > 300)
     or cardinality(v_lg) > 8 or char_length(array_to_string(v_lg, ',')) > 120 then
    raise exception 'profile_invalid' using errcode = 'VF051';
  end if;
  insert into public.partner_profiles (partner_id, speciality, address, phone, languages, description, updated_at, updated_by)
  values (p_partner_id, v_sp, v_ad, v_ph, v_lg, v_ds, now(), auth.uid())
  on conflict (partner_id) do update
    set speciality = excluded.speciality, address = excluded.address, phone = excluded.phone, languages = excluded.languages,
        description = excluded.description, updated_at = now(), updated_by = auth.uid();
  perform public.visit_audit_add(auth.uid(), p_partner_id, 'profile_set', 'partner', p_partner_id);
  return true;
end $$;

-- What a patient may see on the doctor list: speciality, address, languages, description, only for clinics that are listed.
-- System path (the backend calls it right after partners_nearby, with the ids that query returned).
create or replace function public.partner_profiles_public(p_ids uuid[])
returns table (partner_id uuid, speciality text, address text, languages text[], description text)
language sql stable security definer set search_path = '' as $$
  select pr.partner_id, pr.speciality, pr.address, pr.languages, pr.description
    from public.partner_profiles pr join public.partners p on p.id = pr.partner_id
   where pr.partner_id = any(coalesce(p_ids, '{}'::uuid[])) and p.active and p.hidden_at is null
$$;

-- The patient's own list: now carries the clinic code (so "change time" opens the slot picker on the same clinic), and the
-- address once the booking is confirmed or done. The phone is the profile phone when set, else the partner phone.
drop function if exists public.visit_my_list();
create function public.visit_my_list()
returns table (
  id uuid, clinic_label text, clinic_phone text, slot_start timestamptz, slot_end timestamptz, requested_start timestamptz,
  status text, reply_note text, expires_at timestamptz, share_brief boolean, share_contact boolean,
  share_expires_at timestamptz, share_active boolean, link_id uuid, created_at timestamptz,
  clinic_code text, clinic_address text
)
language sql stable security definer set search_path = '' as $$
  select r.id, p.label,
         case when r.status in ('confirmed', 'completed') then coalesce(pr.phone, p.phone) end,
         r.slot_start, r.slot_end, r.requested_start,
         case when r.status in ('requested', 'proposed_other_time') and r.expires_at <= now() then 'expired' else r.status end,
         r.reply_note, r.expires_at, r.share_brief, r.share_contact, r.share_expires_at,
         coalesce((select l.revoked_at is null and l.expires_at > now() from public.case_share_links l where l.id = r.link_id), false),
         r.link_id, r.created_at,
         p.code,
         case when r.status in ('confirmed', 'completed') then pr.address end
    from public.appointment_requests r
    join public.partners p on p.id = r.partner_id
    left join public.partner_profiles pr on pr.partner_id = r.partner_id
   where r.patient_user_id = auth.uid() and r.slot_start is not null
   order by r.created_at desc
   limit 100
$$;

-- ── 3. notice params ──────────────────────────────────────────────────────────────────────────
alter table public.notices add column params jsonb check (params is null or (jsonb_typeof(params) = 'object' and pg_column_size(params) < 512));
alter table public.notices drop constraint if exists notices_type_check;
alter table public.notices add constraint notices_type_check check (type in (
  'new_request', 'confirmed', 'declined', 'proposed_other_time', 'proposal_accepted', 'proposal_declined',
  'cancelled_by_patient', 'cancelled_by_clinic', 'expired', 'share_revoked', 'rescheduled'
));

-- Every notice about a booking carries the clinic label and the slot instant as params (the app writes the sentence in the
-- patient's language). Nothing else: never a name, never anything about health.
create or replace function app_private.notices_fill_params() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if new.params is null and new.target_id is not null and new.target_kind in ('booking', 'clinic_request') then
    select jsonb_build_object('clinic', p.label, 'at', to_char(r.slot_start at time zone 'UTC', 'YYYY-MM-DD"T"HH24:MI:SS"+00:00"'))
      into new.params
      from public.appointment_requests r join public.partners p on p.id = r.partner_id
     where r.id = new.target_id and r.slot_start is not null;
  end if;
  return new;
end $$;
create trigger notices_fill_params before insert on public.notices
  for each row execute function app_private.notices_fill_params();

drop function if exists public.notices_list(text, boolean, integer, timestamptz);
create function public.notices_list(
  p_audience text default null, p_unread_only boolean default false, p_limit integer default 30, p_before timestamptz default null
)
returns table (
  id uuid, audience text, partner_id uuid, type text, title text, body text, target_kind text, target_id uuid,
  created_at timestamptz, read_at timestamptz, params jsonb
)
language sql stable security definer set search_path = '' as $$
  select n.id, n.audience, n.partner_id, n.type, n.title, n.body, n.target_kind, n.target_id, n.created_at, n.read_at, n.params
    from public.notices n
   where n.user_id = auth.uid()
     and (p_audience is null or n.audience = p_audience)
     and (n.partner_id is null or n.audience = 'patient' or exists (
            select 1 from public.partner_members m where m.partner_id = n.partner_id and m.user_id = auth.uid()))
     and (not coalesce(p_unread_only, false) or n.read_at is null)
     and (p_before is null or n.created_at < p_before)
   order by n.created_at desc, n.id desc
   limit least(greatest(coalesce(p_limit, 30), 1), 100)
$$;

-- ── 4. reschedule ─────────────────────────────────────────────────────────────────────────────
-- One step "change time" at the SAME clinic, for a waiting or a confirmed booking. The new time is a new request: the old time
-- is released, the booking goes back to `requested` and the clinic decides again (a confirmed visit is NOT kept while the clinic
-- has not answered). False for a booking that is not this account's or not in that state; slot_unavailable for a time that is not
-- free (also the same time, or a clinic that no longer takes patients or has blocked this account: indistinguishable).
create or replace function public.visit_patient_reschedule(p_id uuid, p_new_start timestamptz)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  v_partner uuid;
  r public.appointment_requests%rowtype;
  v_end timestamptz;
  v_held integer;
  v_cap integer;
  v_expiry_h integer;
begin
  if auth.uid() is null then
    raise exception 'not signed in' using errcode = '28000';
  end if;
  select partner_id into v_partner from public.appointment_requests where id = p_id and patient_user_id = auth.uid() and slot_start is not null;
  if v_partner is null then
    return false;
  end if;
  perform public.visit_lock_clinic(v_partner);
  select * into r from public.appointment_requests
   where id = p_id and patient_user_id = auth.uid() and slot_start is not null
     and status in ('requested', 'confirmed') and slot_end > now()
     and not (status = 'requested' and expires_at <= now())
   for update;
  if not found then
    return false;
  end if;
  if p_new_start is null or p_new_start = r.slot_start or not public.clinic_accepting(v_partner)
     or exists (select 1 from public.clinic_patient_blocks b where b.partner_id = v_partner and b.patient_user_id = auth.uid() and b.lifted_at is null) then
    raise exception 'slot_unavailable' using errcode = 'VF031';
  end if;
  select s.slot_end, public.visit_held(v_partner, s.slot_start, s.slot_end, r.id), s.capacity
    into v_end, v_held, v_cap from public.visit_slots(v_partner, 60) s where s.slot_start = p_new_start;
  if v_end is null or v_held >= v_cap then
    raise exception 'slot_unavailable' using errcode = 'VF031';
  end if;
  select coalesce((select b.expiry_hours from public.clinic_booking_settings b where b.partner_id = v_partner), 24) into v_expiry_h;
  update public.appointment_requests
     set status = 'requested', requested_start = null, slot_start = p_new_start, slot_end = v_end,
         preferred_date = (p_new_start at time zone 'Asia/Kolkata')::date, slot = public.visit_part_of_day(p_new_start),
         expires_at = least(now() + make_interval(hours => v_expiry_h), p_new_start),
         reply_note = null, answered_at = null, decided_at = null
   where id = r.id;
  perform public.visit_notice_members(v_partner, null, 'rescheduled', 'Appointment time changed',
    'A patient asked to move their visit to ' || public.visit_fmt(p_new_start) || '. Open it to confirm, decline or suggest another time.', r.id);
  perform public.visit_audit_add(auth.uid(), v_partner, 'booking_rescheduled', 'booking', r.id);
  return true;
end $$;

-- ── grants ────────────────────────────────────────────────────────────────────────────────────
revoke all on function
  public.visit_brief_snapshot_set(uuid, jsonb), public.visit_clinic_brief(uuid, uuid, boolean),
  public.clinic_profile_get(uuid), public.clinic_profile_set(uuid, text, text, text, text[], text),
  public.partner_profiles_public(uuid[]), public.visit_my_list(), public.notices_list(text, boolean, integer, timestamptz),
  public.visit_patient_reschedule(uuid, timestamptz)
  from public, anon, authenticated, service_role;
grant execute on function
  public.visit_brief_snapshot_set(uuid, jsonb), public.visit_clinic_brief(uuid, uuid, boolean),
  public.clinic_profile_get(uuid), public.clinic_profile_set(uuid, text, text, text, text[], text),
  public.visit_my_list(), public.notices_list(text, boolean, integer, timestamptz),
  public.visit_patient_reschedule(uuid, timestamptz)
  to authenticated;
grant execute on function public.partner_profiles_public(uuid[]) to app_system;
