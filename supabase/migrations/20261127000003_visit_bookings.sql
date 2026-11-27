-- Visit Flow v2, part 3 of 4: the booking itself. Atomic slot holds, the status machine, expiry, patient shares you can see and
-- revoke, consent v2, abuse limits and an owner health view.
--
--   STATUS MACHINE (new bookings, rows with slot_start):
--     requested -> confirmed | declined | proposed_other_time | cancelled_by_patient | expired
--     proposed_other_time -> confirmed (patient accepts) | cancelled_by_patient (patient declines or cancels) | expired
--     confirmed -> cancelled_by_patient | cancelled_by_clinic | completed | no_show
--     (declined, cancelled_*, expired, completed, no_show are final.) The old 'cancelled' status only exists on old rows.
--   ATOMIC: every request and every proposal first takes a per-clinic advisory transaction lock, then counts the bookings that
--     hold the slot. Two people asking at the same moment are served one after the other, so a slot can never hold more than its
--     capacity. (An advisory lock is used because capacity can be more than 1, which a plain unique index cannot express.)
--   NO LEAKS: patient details, the case link and the notices live in their own places and are removed or revoked when a booking
--     ends without a visit. A notice and an audit row never hold a name or anything about health.
--   Every state change writes its notices and one content-free audit row in the same transaction.
-- Rollback: supabase/rollback/20261127000003_visit_bookings.down.sql.

-- ── helpers ───────────────────────────────────────────────────────────────────────────────────
create or replace function public.visit_part_of_day(p_ts timestamptz) returns text
language sql immutable set search_path = '' as $$
  select case when extract(hour from p_ts at time zone 'Asia/Kolkata') < 12 then 'morning'
              when extract(hour from p_ts at time zone 'Asia/Kolkata') < 16 then 'afternoon' else 'evening' end
$$;

create or replace function public.visit_fmt(p_ts timestamptz) returns text
language sql immutable set search_path = '' as $$
  select to_char(p_ts at time zone 'Asia/Kolkata', 'DD Mon, HH24:MI')
$$;

create or replace function public.visit_lock_clinic(p_partner uuid) returns void
language sql security definer set search_path = '' as $$
  select pg_advisory_xact_lock(hashtextextended('visit_clinic:' || p_partner::text, 0))
$$;

create or replace function public.visit_revoke_link(p_link uuid) returns void
language sql security definer set search_path = '' as $$
  update public.case_share_links set revoked_at = now() where id = p_link and revoked_at is null
$$;

-- ── abuse: a clinic blocks a patient from asking again (soft, auditable, reversible) ──────────
create table public.clinic_patient_blocks (
  id                uuid primary key default gen_random_uuid(),
  partner_id        uuid not null references public.partners (id) on delete cascade,
  patient_user_id   uuid not null references auth.users (id) on delete cascade,
  origin_booking_id uuid references public.appointment_requests (id) on delete set null,
  blocked_by        uuid references auth.users (id) on delete set null,
  blocked_at        timestamptz not null default now(),
  lifted_by         uuid references auth.users (id) on delete set null,
  lifted_at         timestamptz
);
create unique index clinic_patient_blocks_active_uidx on public.clinic_patient_blocks (partner_id, patient_user_id) where lifted_at is null;
alter table public.clinic_patient_blocks enable row level security;
alter table public.clinic_patient_blocks force row level security;
revoke all on public.clinic_patient_blocks from public, anon, authenticated, service_role;

-- ── the patient asks ──────────────────────────────────────────────────────────────────────────
-- Ask a clinic (by its code) for one specific slot. Returns the new booking id, or NULL when the clinic is not taking patients.
-- Refused with a plain code: consent_required, details_invalid, share_invalid, slot_unavailable (also used when the clinic has
-- blocked this account, so a block is never revealed), too_many_pending (3 waiting at once), too_many_requests (10 in a day),
-- already_requested_here (one waiting or upcoming booking per clinic), run_not_shareable.
create or replace function public.visit_request(
  p_code text, p_slot_start timestamptz, p_consent boolean, p_consent_version text,
  p_share_brief boolean, p_share_contact boolean, p_share_days integer,
  p_name text, p_age integer, p_sex text, p_booked_for text, p_contact text,
  p_case_id uuid default null, p_run_id uuid default null
)
returns uuid
language plpgsql security definer set search_path = '' as $$
declare
  v_owner uuid := auth.uid();
  v_partner uuid;
  v_label text;
  v_name text := trim(coalesce(p_name, ''));
  v_days integer := coalesce(p_share_days, 30);
  v_contact text := nullif(trim(coalesce(p_contact, '')), '');
  v_end timestamptz;
  v_held integer;
  v_cap integer;
  v_expiry_h integer := 24;
  v_link uuid;
  v_token text;
  v_new boolean;
  v_id uuid;
begin
  if v_owner is null then
    raise exception 'not signed in' using errcode = '28000';
  end if;
  if p_consent is not true then
    raise exception 'consent_required' using errcode = 'PT008';
  end if;
  if p_consent_version is null or p_consent_version !~ '^[a-z0-9._-]{1,20}$' then
    raise exception 'consent_required' using errcode = 'PT008';
  end if;
  if char_length(v_name) not between 1 and 80 or p_age is null or p_age not between 0 and 120
     or p_sex not in ('female', 'male', 'other') or coalesce(p_booked_for, 'self') not in ('self', 'someone_else')
     or (v_contact is not null and v_contact !~ '^\+?[0-9][0-9 -]{6,19}$')
     or (p_share_contact is true and v_contact is null) then
    raise exception 'details_invalid' using errcode = 'VF020';
  end if;
  if v_days not between 1 and 60 or (p_share_brief is true and (p_case_id is null or p_run_id is null))
     or ((p_case_id is null) <> (p_run_id is null)) then
    raise exception 'share_invalid' using errcode = 'VF021';
  end if;
  select p.id, p.label into v_partner, v_label from public.partners p where p.code = upper(trim(p_code));
  if v_partner is null or not public.clinic_accepting(v_partner) then
    return null;
  end if;

  -- limits, checked under a lock for this patient so two taps cannot both pass
  perform pg_advisory_xact_lock(hashtextextended('visit_patient:' || v_owner::text, 0));
  if exists (select 1 from public.clinic_patient_blocks b where b.partner_id = v_partner and b.patient_user_id = v_owner and b.lifted_at is null) then
    raise exception 'slot_unavailable' using errcode = 'VF031';
  end if;
  if (select count(*) from public.appointment_requests r
       where r.patient_user_id = v_owner and r.slot_start is not null and r.created_at > now() - interval '24 hours') >= 10 then
    raise exception 'too_many_requests' using errcode = 'VF032';
  end if;
  if (select count(*) from public.appointment_requests r
       where r.patient_user_id = v_owner and r.slot_start is not null and r.status in ('requested', 'proposed_other_time')
         and r.expires_at > now()) >= 3 then
    raise exception 'too_many_pending' using errcode = 'VF033';
  end if;
  if exists (select 1 from public.appointment_requests r
              where r.patient_user_id = v_owner and r.partner_id = v_partner and r.slot_start is not null
                and ((r.status in ('requested', 'proposed_other_time') and r.expires_at > now())
                     or (r.status = 'confirmed' and r.slot_end > now()))) then
    raise exception 'already_requested_here' using errcode = 'VF034';
  end if;

  -- the slot, under the clinic's lock
  perform public.visit_lock_clinic(v_partner);
  select s.slot_end, s.held, s.capacity into v_end, v_held, v_cap from public.visit_slots(v_partner, 60) s where s.slot_start = p_slot_start;
  if v_end is null or v_held >= v_cap then
    raise exception 'slot_unavailable' using errcode = 'VF031';
  end if;
  select coalesce((select b.expiry_hours from public.clinic_booking_settings b where b.partner_id = v_partner), 24) into v_expiry_h;

  -- the brief (a finished case) goes to the clinic only if the patient chose to share it, until the date they chose
  if p_share_brief is true then
    if not exists (
         select 1 from public.workflow_runs r
          where r.id = p_run_id and r.case_id = p_case_id and r.owner_user_id = v_owner and r.status in ('complete', 'partial')
       ) or not exists (select 1 from public.analysis_artifacts a where a.run_id = p_run_id and a.kind = 'case_report') then
      raise exception 'run_not_shareable' using errcode = 'CS001';
    end if;
    v_token := translate(encode(extensions.gen_random_bytes(32), 'base64'), '+/=', '-_');
    insert into public.case_share_links (owner_user_id, case_id, run_id, token_hash, expires_at, partner_id, consent_at)
    values (v_owner, p_case_id, p_run_id, encode(sha256(convert_to(v_token, 'utf8')), 'hex'), now() + make_interval(days => v_days), v_partner, now())
    on conflict (partner_id, run_id) where partner_id is not null and revoked_at is null
      do update set expires_at = least(public.case_share_links.created_at + interval '60 days', now() + make_interval(days => v_days)),
                    consent_at = now()
    returning id into v_link;
  end if;

  v_new := not exists (select 1 from public.appointment_requests r where r.patient_user_id = v_owner and r.partner_id = v_partner)
       and not exists (select 1 from public.case_share_links l where l.owner_user_id = v_owner and l.partner_id = v_partner
                        and l.id is distinct from v_link);

  insert into public.appointment_requests (
    partner_id, patient_user_id, preferred_date, slot, link_id, is_new_patient, status,
    slot_start, slot_end, expires_at, consent_at, consent_version, share_brief, share_contact, share_expires_at
  ) values (
    v_partner, v_owner, (p_slot_start at time zone 'Asia/Kolkata')::date, public.visit_part_of_day(p_slot_start), v_link, v_new, 'requested',
    p_slot_start, v_end, least(now() + make_interval(hours => v_expiry_h), p_slot_start), now(), p_consent_version,
    coalesce(p_share_brief, false), coalesce(p_share_contact, false),
    case when p_share_brief is true then now() + make_interval(days => v_days) end
  ) returning id into v_id;
  insert into public.appointment_patient_details (request_id, name, age, sex, booked_for, contact)
  values (v_id, v_name, p_age, p_sex, coalesce(p_booked_for, 'self'), case when p_share_contact is true then v_contact end);

  perform public.visit_notice_members(v_partner, null, 'new_request', 'New appointment request',
    'A patient asked for ' || public.visit_fmt(p_slot_start) || '. Open it to confirm, decline or suggest another time.', v_id);
  perform public.visit_audit_add(v_owner, v_partner, 'booking_requested', 'booking', v_id);
  return v_id;
end $$;

-- ── the clinic acts ───────────────────────────────────────────────────────────────────────────
-- Confirm or decline a waiting request. Any member (owner, doctor or staff). False (never an error) for a non-member, an
-- unknown request, one already answered, one that has expired, or one whose time has passed.
create or replace function public.visit_clinic_decide(p_partner_id uuid, p_id uuid, p_action text, p_note text default null)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  r public.appointment_requests%rowtype;
  v_label text;
begin
  if p_action not in ('confirm', 'decline') then
    raise exception 'action_invalid' using errcode = 'VF040';
  end if;
  if public.clinic_member_role(p_partner_id) is null then
    return false;
  end if;
  select * into r from public.appointment_requests
   where id = p_id and partner_id = p_partner_id and slot_start is not null and status = 'requested'
     and expires_at > now() and slot_start > now()
   for update;
  if not found then
    return false;
  end if;
  select label into v_label from public.partners where id = p_partner_id;
  update public.appointment_requests
     set status = case p_action when 'confirm' then 'confirmed' else 'declined' end,
         reply_note = nullif(left(trim(coalesce(p_note, '')), 200), ''), answered_at = now(), decided_at = now()
   where id = r.id;
  if p_action = 'decline' and r.link_id is not null then
    perform public.visit_revoke_link(r.link_id);
  end if;
  if p_action = 'confirm' then
    perform public.visit_notice_emit(r.patient_user_id, 'patient', null, 'confirmed', 'Appointment confirmed',
      v_label || ' confirmed your request for ' || public.visit_fmt(r.slot_start) || '.', 'booking', r.id);
  else
    perform public.visit_notice_emit(r.patient_user_id, 'patient', null, 'declined', 'Request declined',
      v_label || ' could not take your request for ' || public.visit_fmt(r.slot_start) || '. You can try another time or clinic.', 'booking', r.id);
  end if;
  perform public.visit_audit_add(auth.uid(), p_partner_id, case p_action when 'confirm' then 'booking_confirmed' else 'booking_declined' end, 'booking', r.id);
  return true;
end $$;

-- Suggest another time for a waiting request. The patient then accepts or declines. The new time is held for them (it counts
-- against capacity) until they answer or it expires; the first time is released.
create or replace function public.visit_clinic_propose(p_partner_id uuid, p_id uuid, p_new_start timestamptz, p_note text default null)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  r public.appointment_requests%rowtype;
  v_label text;
  v_end timestamptz;
  v_held integer;
  v_cap integer;
  v_expiry_h integer;
begin
  if public.clinic_member_role(p_partner_id) is null then
    return false;
  end if;
  perform public.visit_lock_clinic(p_partner_id);
  select * into r from public.appointment_requests
   where id = p_id and partner_id = p_partner_id and slot_start is not null and status = 'requested'
     and expires_at > now() and slot_start > now()
   for update;
  if not found then
    return false;
  end if;
  if p_new_start is null or p_new_start = r.slot_start then
    raise exception 'slot_unavailable' using errcode = 'VF031';
  end if;
  select s.slot_end, public.visit_held(p_partner_id, s.slot_start, s.slot_end, r.id), s.capacity
    into v_end, v_held, v_cap from public.visit_slots(p_partner_id, 60) s where s.slot_start = p_new_start;
  if v_end is null or v_held >= v_cap then
    raise exception 'slot_unavailable' using errcode = 'VF031';
  end if;
  select coalesce((select b.expiry_hours from public.clinic_booking_settings b where b.partner_id = p_partner_id), 24) into v_expiry_h;
  select label into v_label from public.partners where id = p_partner_id;
  update public.appointment_requests
     set status = 'proposed_other_time', requested_start = coalesce(requested_start, slot_start),
         slot_start = p_new_start, slot_end = v_end, preferred_date = (p_new_start at time zone 'Asia/Kolkata')::date,
         slot = public.visit_part_of_day(p_new_start), expires_at = least(now() + make_interval(hours => v_expiry_h), p_new_start),
         reply_note = nullif(left(trim(coalesce(p_note, '')), 200), ''), answered_at = coalesce(answered_at, now())
   where id = r.id;
  perform public.visit_notice_emit(r.patient_user_id, 'patient', null, 'proposed_other_time', 'Another time suggested',
    v_label || ' suggested ' || public.visit_fmt(p_new_start) || '. Please accept or decline.', 'booking', r.id);
  perform public.visit_audit_add(auth.uid(), p_partner_id, 'booking_proposed', 'booking', r.id);
  return true;
end $$;

-- Cancel a CONFIRMED booking (the clinic cannot honour it). The patient is told and the clinic's access to their brief ends.
create or replace function public.visit_clinic_cancel(p_partner_id uuid, p_id uuid, p_note text default null)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  r public.appointment_requests%rowtype;
  v_label text;
begin
  if public.clinic_member_role(p_partner_id) is null then
    return false;
  end if;
  select * into r from public.appointment_requests
   where id = p_id and partner_id = p_partner_id and slot_start is not null and status = 'confirmed' and slot_end > now()
   for update;
  if not found then
    return false;
  end if;
  select label into v_label from public.partners where id = p_partner_id;
  update public.appointment_requests
     set status = 'cancelled_by_clinic', reply_note = nullif(left(trim(coalesce(p_note, '')), 200), ''), decided_at = now()
   where id = r.id;
  if r.link_id is not null then
    perform public.visit_revoke_link(r.link_id);
  end if;
  perform public.visit_notice_emit(r.patient_user_id, 'patient', null, 'cancelled_by_clinic', 'Appointment cancelled',
    v_label || ' cancelled your appointment for ' || public.visit_fmt(r.slot_start) || '. You can book another time.', 'booking', r.id);
  perform public.visit_audit_add(auth.uid(), p_partner_id, 'booking_cancelled_clinic', 'booking', r.id);
  return true;
end $$;

-- "Came" or "did not come", once the slot has begun. Sets the new status and the old attendance mark together.
create or replace function public.visit_clinic_attendance(p_partner_id uuid, p_id uuid, p_attendance text)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if p_attendance not in ('came', 'no_show') then
    raise exception 'attendance_invalid' using errcode = 'PT016';
  end if;
  if public.clinic_member_role(p_partner_id) is null then
    return false;
  end if;
  update public.appointment_requests
     set status = case p_attendance when 'came' then 'completed' else 'no_show' end,
         attendance = p_attendance, attendance_at = now(), decided_at = now()
   where id = p_id and partner_id = p_partner_id and slot_start is not null and status = 'confirmed' and slot_start <= now();
  if found then
    perform public.visit_audit_add(auth.uid(), p_partner_id, 'booking_' || p_attendance, 'booking', p_id);
  end if;
  return found;
end $$;

-- ── the patient acts ──────────────────────────────────────────────────────────────────────────
create or replace function public.visit_patient_cancel(p_id uuid)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  r public.appointment_requests%rowtype;
begin
  select * into r from public.appointment_requests
   where id = p_id and patient_user_id = auth.uid() and slot_start is not null
     and status in ('requested', 'confirmed', 'proposed_other_time') and slot_end > now()
   for update;
  if not found then
    return false;
  end if;
  update public.appointment_requests set status = 'cancelled_by_patient', decided_at = now() where id = r.id;
  if r.link_id is not null then
    perform public.visit_revoke_link(r.link_id);
  end if;
  perform public.visit_notice_members(r.partner_id, null, 'cancelled_by_patient', 'Appointment cancelled',
    'A patient cancelled the visit on ' || public.visit_fmt(r.slot_start) || '.', r.id);
  perform public.visit_audit_add(auth.uid(), r.partner_id, 'booking_cancelled_patient', 'booking', r.id);
  return true;
end $$;

-- Accept or decline the time the clinic suggested.
create or replace function public.visit_patient_respond(p_id uuid, p_accept boolean)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  r public.appointment_requests%rowtype;
begin
  select * into r from public.appointment_requests
   where id = p_id and patient_user_id = auth.uid() and slot_start is not null and status = 'proposed_other_time'
     and expires_at > now() and slot_start > now()
   for update;
  if not found then
    return false;
  end if;
  if p_accept then
    update public.appointment_requests set status = 'confirmed', decided_at = null where id = r.id;
    perform public.visit_notice_members(r.partner_id, null, 'proposal_accepted', 'Time accepted',
      'A patient accepted ' || public.visit_fmt(r.slot_start) || '.', r.id);
    perform public.visit_audit_add(auth.uid(), r.partner_id, 'proposal_accepted', 'booking', r.id);
  else
    update public.appointment_requests set status = 'cancelled_by_patient', decided_at = now() where id = r.id;
    if r.link_id is not null then
      perform public.visit_revoke_link(r.link_id);
    end if;
    perform public.visit_notice_members(r.partner_id, null, 'proposal_declined', 'Time declined',
      'A patient declined the suggested time ' || public.visit_fmt(r.slot_start) || '.', r.id);
    perform public.visit_audit_add(auth.uid(), r.partner_id, 'proposal_declined', 'booking', r.id);
  end if;
  return true;
end $$;

-- The patient's own bookings (new-style ones), soonest activity first. A waiting booking whose time to answer has run out
-- reads "expired" even before the sweep has run. The clinic's phone is shown only once a booking is confirmed.
create or replace function public.visit_my_list()
returns table (
  id uuid, clinic_label text, clinic_phone text, slot_start timestamptz, slot_end timestamptz, requested_start timestamptz,
  status text, reply_note text, expires_at timestamptz, share_brief boolean, share_contact boolean,
  share_expires_at timestamptz, share_active boolean, link_id uuid, created_at timestamptz
)
language sql stable security definer set search_path = '' as $$
  select r.id, p.label,
         case when r.status in ('confirmed', 'completed') then p.phone end,
         r.slot_start, r.slot_end, r.requested_start,
         case when r.status in ('requested', 'proposed_other_time') and r.expires_at <= now() then 'expired' else r.status end,
         r.reply_note, r.expires_at, r.share_brief, r.share_contact, r.share_expires_at,
         coalesce((select l.revoked_at is null and l.expires_at > now() from public.case_share_links l where l.id = r.link_id), false),
         r.link_id, r.created_at
    from public.appointment_requests r
    join public.partners p on p.id = r.partner_id
   where r.patient_user_id = auth.uid() and r.slot_start is not null
   order by r.created_at desc
   limit 100
$$;

-- ── the clinic's list ─────────────────────────────────────────────────────────────────────────
-- Waiting requests first (soonest slot first), then the rest by slot, newest first. Members only. The patient-details block
-- (name, age, sex) is shown while a booking is alive or done, never after it was declined, cancelled or expired. The contact is
-- shown only if the patient chose to share it AND the booking is confirmed or done. The case link is returned only while it is
-- valid. Nothing here is the patient's account identity.
create or replace function public.visit_clinic_list(
  p_partner_id uuid, p_status text default null, p_from timestamptz default null, p_to timestamptz default null, p_limit integer default 200
)
returns table (
  id uuid, status text, slot_start timestamptz, slot_end timestamptz, requested_start timestamptz, is_new_patient boolean,
  reply_note text, expires_at timestamptz, answered_at timestamptz, created_at timestamptz, link_id uuid,
  patient_name text, patient_age smallint, patient_sex text, booked_for text, patient_contact text,
  consent_version text, share_brief boolean, share_contact boolean, share_expires_at timestamptz, patient_blocked boolean
)
language sql stable security definer set search_path = '' as $$
  with x as (
    select r.*, case when r.status in ('requested', 'proposed_other_time') and r.expires_at <= now() then 'expired' else r.status end as st
      from public.appointment_requests r
     where r.partner_id = p_partner_id and r.slot_start is not null and public.clinic_member_role(p_partner_id) is not null
  )
  select x.id, x.st, x.slot_start, x.slot_end, x.requested_start, x.is_new_patient, x.reply_note, x.expires_at, x.answered_at,
         x.created_at,
         case when x.share_brief and x.st in ('requested', 'proposed_other_time', 'confirmed', 'completed', 'no_show')
                   and exists (select 1 from public.case_share_links l where l.id = x.link_id and l.revoked_at is null and l.expires_at > now())
              then x.link_id end,
         case when x.st in ('requested', 'proposed_other_time', 'confirmed', 'completed', 'no_show') then d.name end,
         case when x.st in ('requested', 'proposed_other_time', 'confirmed', 'completed', 'no_show') then d.age end,
         case when x.st in ('requested', 'proposed_other_time', 'confirmed', 'completed', 'no_show') then d.sex end,
         case when x.st in ('requested', 'proposed_other_time', 'confirmed', 'completed', 'no_show') then d.booked_for end,
         case when x.share_contact and x.st in ('confirmed', 'completed', 'no_show') then d.contact end,
         x.consent_version, x.share_brief, x.share_contact, x.share_expires_at,
         exists (select 1 from public.clinic_patient_blocks b where b.partner_id = x.partner_id and b.patient_user_id = x.patient_user_id and b.lifted_at is null)
    from x left join public.appointment_patient_details d on d.request_id = x.id
   where (p_status is null or x.st = p_status)
     and (p_from is null or x.slot_start >= p_from) and (p_to is null or x.slot_start < p_to)
   order by (x.st in ('requested', 'proposed_other_time')) desc,
            case when x.st in ('requested', 'proposed_other_time') then x.slot_start end asc,
            x.slot_start desc
   limit least(greatest(coalesce(p_limit, 200), 1), 500)
$$;

-- ── patient shares: see them, revoke them ─────────────────────────────────────────────────────
-- Every case this account sent to a clinic (these were hidden from the patient before). Never the token (there is none to give).
create or replace function public.visit_shares_list()
returns table (
  link_id uuid, clinic_label text, booking_id uuid, booking_status text, created_at timestamptz, expires_at timestamptz,
  revoked_at timestamptz, active boolean, view_count integer, last_viewed_at timestamptz
)
language sql stable security definer set search_path = '' as $$
  select l.id, p.label, b.id,
         case when b.status in ('requested', 'proposed_other_time') and b.expires_at <= now() then 'expired' else b.status end,
         l.created_at, l.expires_at, l.revoked_at, l.revoked_at is null and l.expires_at > now(), l.view_count, l.last_viewed_at
    from public.case_share_links l
    join public.partners p on p.id = l.partner_id
    left join lateral (
      select x.id, x.status, x.expires_at from public.appointment_requests x
       where x.link_id = l.id order by x.created_at desc limit 1
    ) b on true
   where l.owner_user_id = auth.uid() and l.partner_id is not null
   order by l.created_at desc
   limit 100
$$;

-- Revoke one clinic-bound share. The clinic loses access at once; a waiting, proposed or upcoming booking that used it is
-- cancelled (and the clinic is told); a visit that already happened is left as it was. Returns the booking (if any) so the
-- backend can send the notice. False for a link that is not this account's, or already revoked.
create or replace function public.visit_share_revoke(p_link_id uuid)
returns table (revoked boolean, booking_id uuid, partner_id uuid)
language plpgsql security definer set search_path = '' as $$
declare
  l public.case_share_links%rowtype;
  b public.appointment_requests%rowtype;
  v_first uuid;
begin
  select * into l from public.case_share_links x
   where x.id = p_link_id and x.owner_user_id = auth.uid() and x.partner_id is not null and x.revoked_at is null
   for update;
  if not found then
    return query select false, null::uuid, null::uuid;
    return;
  end if;
  update public.case_share_links set revoked_at = now() where id = l.id;
  for b in
    select * from public.appointment_requests x
     where x.link_id = l.id and x.status in ('requested', 'confirmed', 'proposed_other_time') for update
  loop
    v_first := coalesce(v_first, b.id);
    if b.slot_start is not null then
      update public.appointment_requests set status = 'cancelled_by_patient', decided_at = now() where id = b.id;
      perform public.visit_notice_members(b.partner_id, null, 'cancelled_by_patient', 'Appointment cancelled',
        'A patient cancelled the visit on ' || public.visit_fmt(b.slot_start) || '.', b.id);
    else
      update public.appointment_requests set status = 'cancelled', decided_at = now() where id = b.id;
    end if;
    perform public.visit_audit_add(auth.uid(), l.partner_id, 'share_revoked_booking_cancelled', 'booking', b.id);
  end loop;
  if v_first is null then
    perform public.visit_audit_add(auth.uid(), l.partner_id, 'share_revoked', 'share', l.id);
  end if;
  return query select true, v_first, l.partner_id;
end $$;

-- ── blocks ────────────────────────────────────────────────────────────────────────────────────
-- A clinic stops one patient from asking again, chosen from one of that patient's bookings (the clinic never learns an account
-- id). Soft: the patient is told nothing, only that the slot "is not available". Owner or doctor. Reversible.
create or replace function public.clinic_patient_block(p_partner_id uuid, p_booking_id uuid, p_block boolean)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  v_patient uuid;
begin
  if public.clinic_member_role(p_partner_id) not in ('owner', 'doctor') then
    return false;
  end if;
  select r.patient_user_id into v_patient from public.appointment_requests r
   where r.id = p_booking_id and r.partner_id = p_partner_id and r.slot_start is not null;
  if v_patient is null then
    return false;
  end if;
  if p_block then
    insert into public.clinic_patient_blocks (partner_id, patient_user_id, origin_booking_id, blocked_by)
    values (p_partner_id, v_patient, p_booking_id, auth.uid())
    on conflict (partner_id, patient_user_id) where lifted_at is null do nothing;
    perform public.visit_audit_add(auth.uid(), p_partner_id, 'patient_blocked', 'booking', p_booking_id);
  else
    update public.clinic_patient_blocks set lifted_at = now(), lifted_by = auth.uid()
     where partner_id = p_partner_id and patient_user_id = v_patient and lifted_at is null;
    perform public.visit_audit_add(auth.uid(), p_partner_id, 'patient_unblocked', 'booking', p_booking_id);
  end if;
  return true;
end $$;

create or replace function public.clinic_blocks_list(p_partner_id uuid)
returns table (id uuid, booking_id uuid, patient_name text, blocked_at timestamptz)
language sql stable security definer set search_path = '' as $$
  select b.id, b.origin_booking_id, d.name, b.blocked_at
    from public.clinic_patient_blocks b
    left join public.appointment_patient_details d on d.request_id = b.origin_booking_id
   where b.partner_id = p_partner_id and b.lifted_at is null and public.clinic_member_role(p_partner_id) in ('owner', 'doctor')
   order by b.blocked_at desc
   limit 200
$$;

-- ── the old endpoints keep working, and now also handle new-style bookings ────────────────────
create or replace function public.appointment_cancel(p_id uuid)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if exists (select 1 from public.appointment_requests where id = p_id and patient_user_id = auth.uid() and slot_start is not null) then
    return public.visit_patient_cancel(p_id);
  end if;
  update public.appointment_requests
     set status = 'cancelled', decided_at = now()
   where id = p_id and patient_user_id = auth.uid() and status in ('requested', 'confirmed');
  return found;
end $$;

create or replace function public.clinic_appointment_decide(p_partner_id uuid, p_id uuid, p_status text, p_reply text default null)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if p_status not in ('confirmed', 'declined') then
    raise exception 'appointment_invalid_status' using errcode = 'PT013';
  end if;
  if not public.clinic_is_member(p_partner_id) then
    return false;
  end if;
  if exists (select 1 from public.appointment_requests where id = p_id and partner_id = p_partner_id and slot_start is not null) then
    return public.visit_clinic_decide(p_partner_id, p_id, case p_status when 'confirmed' then 'confirm' else 'decline' end, p_reply);
  end if;
  update public.appointment_requests
     set status = p_status, reply_note = nullif(left(trim(coalesce(p_reply, '')), 200), ''), decided_at = now()
   where id = p_id and partner_id = p_partner_id and status = 'requested' and preferred_date >= public.ist_today();
  return found;
end $$;

-- ── expiry ────────────────────────────────────────────────────────────────────────────────────
-- For the backend's system role (the sweep). Expires every waiting or proposed booking that ran out of time to be answered or
-- whose slot has begun, revokes its share, and writes a notice for the patient and one for every clinic member. Safe to run
-- often and from two places at once (rows already taken are skipped).
create or replace function public.visit_expire_sweep()
returns table (id uuid, patient_user_id uuid, partner_id uuid)
language plpgsql security definer set search_path = '' as $$
declare
  r record;
  v_label text;
begin
  for r in
    select x.id, x.patient_user_id, x.partner_id, x.slot_start, x.link_id, x.status
      from public.appointment_requests x
     where x.slot_start is not null and x.status in ('requested', 'proposed_other_time')
       and (x.expires_at <= now() or x.slot_start <= now())
     order by x.expires_at
     limit 500
     for update skip locked
  loop
    update public.appointment_requests set status = 'expired', decided_at = now() where public.appointment_requests.id = r.id;
    if r.link_id is not null then
      perform public.visit_revoke_link(r.link_id);
    end if;
    select p.label into v_label from public.partners p where p.id = r.partner_id;
    perform public.visit_notice_emit(r.patient_user_id, 'patient', null, 'expired', 'Request expired',
      'No answer came in time for your request for ' || public.visit_fmt(r.slot_start) || '. You can try again.', 'booking', r.id);
    perform public.visit_notice_members(r.partner_id, null, 'expired', 'Request expired',
      'A request for ' || public.visit_fmt(r.slot_start) || ' expired without an answer.', r.id);
    perform public.visit_audit_add(null, r.partner_id, 'booking_expired', 'booking', r.id, r.status);
    id := r.id; patient_user_id := r.patient_user_id; partner_id := r.partner_id;
    return next;
  end loop;
end $$;

-- Retention for the patient-details block. Details of bookings that never became a visit are removed p_ended_days after the
-- booking ended (default 7). Details of finished visits are removed p_visit_days after the slot; 0 keeps them (off).
create or replace function public.visit_details_purge(p_ended_days integer default 7, p_visit_days integer default 0)
returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_n integer;
  v_m integer := 0;
begin
  delete from public.appointment_patient_details d using public.appointment_requests r
   where r.id = d.request_id and r.status in ('declined', 'cancelled_by_patient', 'cancelled_by_clinic', 'expired')
     and r.decided_at < now() - make_interval(days => greatest(coalesce(p_ended_days, 7), 1));
  get diagnostics v_n = row_count;
  if coalesce(p_visit_days, 0) > 0 then
    delete from public.appointment_patient_details d using public.appointment_requests r
     where r.id = d.request_id and r.status in ('completed', 'no_show', 'confirmed')
       and r.slot_end < now() - make_interval(days => p_visit_days);
    get diagnostics v_m = row_count;
  end if;
  return v_n + v_m;
end $$;

-- ── owner health view ─────────────────────────────────────────────────────────────────────────
-- Per clinic, the last p_days days of new-style bookings: how many were asked for, answered by the clinic within 24 hours,
-- never answered, cancelled and expired. Counts only: no patient, no name, nothing about health.
create or replace function public.admin_booking_health(p_days integer default 30)
returns table (
  partner_id uuid, clinic_label text, requests bigint, answered_within_24h bigint, unanswered bigint,
  confirmed bigint, declined bigint, cancelled bigint, expired bigint, completed bigint, no_show bigint
)
language sql stable security definer set search_path = '' as $$
  select p.id, p.label, count(*),
         count(*) filter (where r.answered_at is not null and r.answered_at - r.created_at <= interval '24 hours'),
         count(*) filter (where r.answered_at is null and r.status in ('requested', 'expired')),
         count(*) filter (where r.status = 'confirmed'),
         count(*) filter (where r.status = 'declined'),
         count(*) filter (where r.status in ('cancelled_by_patient', 'cancelled_by_clinic')),
         count(*) filter (where r.status = 'expired'),
         count(*) filter (where r.status = 'completed'),
         count(*) filter (where r.status = 'no_show')
    from public.appointment_requests r
    join public.partners p on p.id = r.partner_id
   where r.slot_start is not null and r.created_at >= now() - make_interval(days => greatest(1, least(coalesce(p_days, 30), 365)))
   group by p.id, p.label
   order by count(*) desc
$$;

-- ── grants ────────────────────────────────────────────────────────────────────────────────────
revoke all on function
  public.visit_part_of_day(timestamptz), public.visit_fmt(timestamptz), public.visit_lock_clinic(uuid), public.visit_revoke_link(uuid),
  public.visit_request(text, timestamptz, boolean, text, boolean, boolean, integer, text, integer, text, text, text, uuid, uuid),
  public.visit_clinic_decide(uuid, uuid, text, text), public.visit_clinic_propose(uuid, uuid, timestamptz, text),
  public.visit_clinic_cancel(uuid, uuid, text), public.visit_clinic_attendance(uuid, uuid, text),
  public.visit_patient_cancel(uuid), public.visit_patient_respond(uuid, boolean), public.visit_my_list(),
  public.visit_clinic_list(uuid, text, timestamptz, timestamptz, integer), public.visit_shares_list(), public.visit_share_revoke(uuid),
  public.clinic_patient_block(uuid, uuid, boolean), public.clinic_blocks_list(uuid),
  public.appointment_cancel(uuid), public.clinic_appointment_decide(uuid, uuid, text, text),
  public.visit_expire_sweep(), public.visit_details_purge(integer, integer), public.admin_booking_health(integer)
  from public, anon, authenticated, service_role;

grant execute on function
  public.visit_request(text, timestamptz, boolean, text, boolean, boolean, integer, text, integer, text, text, text, uuid, uuid),
  public.visit_clinic_decide(uuid, uuid, text, text), public.visit_clinic_propose(uuid, uuid, timestamptz, text),
  public.visit_clinic_cancel(uuid, uuid, text), public.visit_clinic_attendance(uuid, uuid, text),
  public.visit_patient_cancel(uuid), public.visit_patient_respond(uuid, boolean), public.visit_my_list(),
  public.visit_clinic_list(uuid, text, timestamptz, timestamptz, integer), public.visit_shares_list(), public.visit_share_revoke(uuid),
  public.clinic_patient_block(uuid, uuid, boolean), public.clinic_blocks_list(uuid),
  public.appointment_cancel(uuid), public.clinic_appointment_decide(uuid, uuid, text, text)
  to authenticated;
grant execute on function public.visit_expire_sweep(), public.visit_details_purge(integer, integer), public.admin_booking_health(integer)
  to app_system;
-- visit_part_of_day, visit_fmt, visit_lock_clinic and visit_revoke_link are internal helpers.
