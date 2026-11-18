-- The second half of the clinic side: how a clinic joins, and how a patient asks it for an appointment.
--   * APPLICATIONS: a signed-in person applies to register a clinic, hospital, lab or doctor (name, city, phone and a
--     registration number). Nothing is listed or created until an administrator approves it: anyone can type a clinic
--     name, and patients are sent to listed clinics. Approving creates the partner on its one-time 30-day trial, adds the
--     applicant as its member, and leaves the phone UNVERIFIED and the map location unset, so it is not shown in "near you"
--     until an administrator has called the number and placed it on the map.
--   * APPOINTMENT REQUESTS: a patient asks a clinic for a day and a part of the day (morning, afternoon, evening). It is a
--     REQUEST, never a booking: the clinic confirms or declines inside the app and can say why. The patient may attach one
--     of their finished cases (it lands in the clinic's inbox exactly as "send to clinic" does) and a name or phone ending
--     they choose to type. They always give explicit consent first (DPDP Act 2023). The clinic is told whether this is the
--     first time this account has contacted it.
--   * The backend's system role can look up who to notify (a clinic's members, a request's patient) so a push notice can be
--     sent. The patient's identity is never returned to a clinic member.
-- Rollback: supabase/rollback/20261122000001_clinic_appointments.down.sql.

-- ── applications ──────────────────────────────────────────────────────────────────────────────
create table public.partner_applications (
  id                uuid primary key default gen_random_uuid(),
  applicant_user_id uuid not null references auth.users (id) on delete cascade,
  label             text not null check (char_length(label) between 2 and 120),
  kind              text not null check (kind in ('hospital', 'clinic', 'lab', 'doctor')),
  city              text not null check (char_length(city) between 1 and 80),
  phone             text not null check (phone ~ '^\+?[0-9][0-9 -]{6,19}$'),
  registration_no   text check (registration_no is null or char_length(registration_no) between 3 and 60),
  status            text not null default 'pending' check (status in ('pending', 'approved', 'rejected')),
  partner_id        uuid references public.partners (id) on delete set null,
  created_at        timestamptz not null default now(),
  decided_at        timestamptz
);
create unique index partner_applications_one_pending_uidx on public.partner_applications (applicant_user_id) where status = 'pending';
alter table public.partner_applications enable row level security;
alter table public.partner_applications force row level security;
revoke all on public.partner_applications from public, anon, authenticated, service_role;

create or replace function public.clinic_apply(
  p_label text, p_kind text, p_city text, p_phone text, p_registration_no text default null
)
returns uuid
language plpgsql security definer set search_path = '' as $$
declare
  v_owner uuid := auth.uid();
  v_id uuid;
begin
  if v_owner is null then
    raise exception 'not signed in' using errcode = '28000';
  end if;
  if exists (select 1 from public.partner_applications a where a.applicant_user_id = v_owner and a.status = 'pending') then
    raise exception 'application_already_pending' using errcode = 'PT009';
  end if;
  insert into public.partner_applications (applicant_user_id, label, kind, city, phone, registration_no)
  values (v_owner, trim(p_label), p_kind, trim(p_city), trim(p_phone), nullif(trim(coalesce(p_registration_no, '')), ''))
  returning id into v_id;
  return v_id;
end $$;

-- The applicant's own latest application: so the screen can say "received, we will call you" instead of showing the form again.
create or replace function public.clinic_apply_status()
returns table (id uuid, label text, status text, created_at timestamptz)
language sql stable security definer set search_path = '' as $$
  select a.id, a.label, a.status, a.created_at
    from public.partner_applications a
   where a.applicant_user_id = auth.uid()
   order by a.created_at desc
   limit 1
$$;

create or replace function public.admin_partner_application_list()
returns table (
  id uuid, label text, kind text, city text, phone text, registration_no text, status text,
  applicant_email text, created_at timestamptz
)
language sql stable security definer set search_path = '' as $$
  select a.id, a.label, a.kind, a.city, a.phone, a.registration_no, a.status, u.email::text, a.created_at
    from public.partner_applications a
    join auth.users u on u.id = a.applicant_user_id
   order by (a.status = 'pending') desc, a.created_at desc
   limit 200
$$;

-- Approve (creates the partner on its one-time trial, makes the applicant its member) or reject. Returns the new partner id
-- when approved. A decided application cannot be decided again.
create or replace function public.admin_partner_application_decide(p_id uuid, p_approve boolean, p_code text default null)
returns uuid
language plpgsql security definer set search_path = '' as $$
declare
  a public.partner_applications%rowtype;
  v_code text;
  v_partner uuid;
begin
  select * into a from public.partner_applications where id = p_id for update;
  if not found or a.status <> 'pending' then
    return null;
  end if;
  if not p_approve then
    update public.partner_applications set status = 'rejected', decided_at = now() where id = p_id;
    return null;
  end if;
  v_code := upper(trim(coalesce(p_code, '')));
  if v_code = '' then
    v_code := left(regexp_replace(upper(a.label), '[^A-Z0-9]', '', 'g'), 10) || lpad((floor(random() * 10000))::int::text, 4, '0');
  end if;
  select c.id into v_partner from public.admin_partner_create(
    v_code, a.label, 0, a.applicant_user_id, a.kind, a.city, null, null, null, a.phone, null,
    case when a.kind = 'doctor' then 'solo_doctor' when a.kind = 'clinic' then 'clinic' else 'hospital' end, 30
  ) c;
  insert into public.partner_members (partner_id, user_id) values (v_partner, a.applicant_user_id) on conflict do nothing;
  update public.partner_applications set status = 'approved', partner_id = v_partner, decided_at = now() where id = p_id;
  return v_partner;
end $$;

-- Where a partner is on the map. A partner with no location is never shown in "near you".
create or replace function public.admin_partner_set_location(p_partner_id uuid, p_lat double precision, p_lng double precision)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  update public.partners set lat = p_lat, lng = p_lng where id = p_partner_id;
  return found;
end $$;

-- ── appointment requests ───────────────────────────────────────────────────────────────────────
create table public.appointment_requests (
  id              uuid primary key default gen_random_uuid(),
  partner_id      uuid not null references public.partners (id) on delete cascade,
  patient_user_id uuid not null references auth.users (id) on delete cascade,
  preferred_date  date not null,
  slot            text not null check (slot in ('morning', 'afternoon', 'evening')),
  patient_label   text check (patient_label is null or char_length(patient_label) between 1 and 80),
  link_id         uuid references public.case_share_links (id) on delete set null,
  is_new_patient  boolean not null,
  status          text not null default 'requested' check (status in ('requested', 'confirmed', 'declined', 'cancelled')),
  reply_note      text check (reply_note is null or char_length(reply_note) <= 200),
  consent_at      timestamptz not null default now(),
  created_at      timestamptz not null default now(),
  decided_at      timestamptz
);
create index appointment_requests_partner_idx on public.appointment_requests (partner_id, created_at desc);
create index appointment_requests_patient_idx on public.appointment_requests (patient_user_id, created_at desc);
-- The same person cannot ask the same clinic twice for the same day and part of the day while one is still open.
create unique index appointment_requests_open_uidx
  on public.appointment_requests (patient_user_id, partner_id, preferred_date, slot)
  where status in ('requested', 'confirmed');
alter table public.appointment_requests enable row level security;
alter table public.appointment_requests force row level security;
revoke all on public.appointment_requests from public, anon, authenticated, service_role;

create or replace function public.ist_today() returns date
language sql stable set search_path = '' as $$ select (now() at time zone 'Asia/Kolkata')::date $$;

-- Ask a clinic for an appointment, by the code on its QR sign. Returns the new request id, or NULL (never an error) when the
-- clinic is not taking patients, so a stale code reveals nothing. Consent is mandatory. An optional finished case goes to the
-- clinic's inbox as it would with "send to clinic".
create or replace function public.appointment_request(
  p_code text, p_date date, p_slot text, p_label text, p_consent boolean,
  p_case_id uuid default null, p_run_id uuid default null
)
returns uuid
language plpgsql security definer set search_path = '' as $$
declare
  v_owner uuid := auth.uid();
  v_partner uuid;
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
  if p_slot not in ('morning', 'afternoon', 'evening') then
    raise exception 'appointment_invalid_slot' using errcode = 'PT010';
  end if;
  if p_date is null or p_date < public.ist_today() or p_date > public.ist_today() + 30 then
    raise exception 'appointment_invalid_date' using errcode = 'PT011';
  end if;
  select p.id into v_partner from public.partners p where p.code = upper(trim(p_code));
  if v_partner is null or not public.clinic_accepting(v_partner) then
    return null;
  end if;
  -- At most five requests waiting for an answer at once, across all clinics: a stuck account cannot flood clinics.
  if (select count(*) from public.appointment_requests r
       where r.patient_user_id = v_owner and r.status = 'requested' and r.preferred_date >= public.ist_today()) >= 5 then
    raise exception 'appointment_too_many' using errcode = 'PT012';
  end if;

  if p_case_id is not null or p_run_id is not null then
    if p_case_id is null or p_run_id is null
       or not exists (
         select 1 from public.workflow_runs r
          where r.id = p_run_id and r.case_id = p_case_id and r.owner_user_id = v_owner and r.status in ('complete', 'partial')
       ) or not exists (
         select 1 from public.analysis_artifacts a where a.run_id = p_run_id and a.kind = 'case_report'
       ) then
      raise exception 'run_not_shareable' using errcode = 'CS001';
    end if;
    v_token := translate(encode(extensions.gen_random_bytes(32), 'base64'), '+/=', '-_');
    insert into public.case_share_links (owner_user_id, case_id, run_id, token_hash, expires_at, partner_id, consent_at, note)
    values (
      v_owner, p_case_id, p_run_id, encode(sha256(convert_to(v_token, 'utf8')), 'hex'), now() + interval '60 days',
      v_partner, now(), nullif(left(trim(coalesce(p_label, '')), 80), '')
    )
    on conflict (partner_id, run_id) where partner_id is not null and revoked_at is null do nothing;
    select l.id into v_link from public.case_share_links l
     where l.partner_id = v_partner and l.run_id = p_run_id and l.revoked_at is null limit 1;
  end if;

  v_new := not exists (select 1 from public.appointment_requests r where r.patient_user_id = v_owner and r.partner_id = v_partner)
       and not exists (select 1 from public.case_share_links l where l.owner_user_id = v_owner and l.partner_id = v_partner
                        and l.id is distinct from v_link);

  insert into public.appointment_requests (partner_id, patient_user_id, preferred_date, slot, patient_label, link_id, is_new_patient)
  values (v_partner, v_owner, p_date, p_slot, nullif(left(trim(coalesce(p_label, '')), 80), ''), v_link, v_new)
  returning id into v_id;
  return v_id;
end $$;

-- The patient's own requests and the clinic's answers. A request whose day has passed without an answer reads "expired".
create or replace function public.appointment_my()
returns table (
  id uuid, clinic_label text, clinic_phone text, preferred_date date, slot text, status text, reply_note text, created_at timestamptz
)
language sql stable security definer set search_path = '' as $$
  select r.id, p.label, p.phone, r.preferred_date, r.slot,
         case when r.status = 'requested' and r.preferred_date < public.ist_today() then 'expired' else r.status end,
         r.reply_note, r.created_at
    from public.appointment_requests r
    join public.partners p on p.id = r.partner_id
   where r.patient_user_id = auth.uid()
   order by r.created_at desc
   limit 50
$$;

create or replace function public.appointment_cancel(p_id uuid)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  update public.appointment_requests
     set status = 'cancelled', decided_at = now()
   where id = p_id and patient_user_id = auth.uid() and status in ('requested', 'confirmed');
  return found;
end $$;

-- A clinic's requests: waiting ones first (soonest day first), then the rest, newest first. Members only; anyone else gets
-- no rows. The patient's identity is not here: only the label they typed, and the case they sent if they sent one.
create or replace function public.clinic_appointments(p_partner_id uuid)
returns table (
  id uuid, preferred_date date, slot text, patient_label text, is_new_patient boolean, status text,
  reply_note text, link_id uuid, created_at timestamptz
)
language sql stable security definer set search_path = '' as $$
  select r.id, r.preferred_date, r.slot, r.patient_label, r.is_new_patient,
         case when r.status = 'requested' and r.preferred_date < public.ist_today() then 'expired' else r.status end,
         r.reply_note, r.link_id, r.created_at
    from public.appointment_requests r
   where r.partner_id = p_partner_id and public.clinic_is_member(p_partner_id)
   order by (r.status = 'requested' and r.preferred_date >= public.ist_today()) desc,
            case when r.status = 'requested' then r.preferred_date end asc,
            r.created_at desc
   limit 200
$$;

-- Confirm or decline a waiting request. False (never an error) for a non-member, an unknown request, or one already answered.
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
  update public.appointment_requests
     set status = p_status, reply_note = nullif(left(trim(coalesce(p_reply, '')), 200), ''), decided_at = now()
   where id = p_id and partner_id = p_partner_id and status = 'requested' and preferred_date >= public.ist_today();
  return found;
end $$;

-- ── for the backend's system role: who to notify ───────────────────────────────────────────────
create or replace function public.partner_member_ids(p_partner_id uuid)
returns table (user_id uuid)
language sql stable security definer set search_path = '' as $$
  select m.user_id from public.partner_members m where m.partner_id = p_partner_id
$$;

create or replace function public.appointment_notify_info(p_id uuid)
returns table (patient_user_id uuid, partner_id uuid, status text)
language sql stable security definer set search_path = '' as $$
  select r.patient_user_id, r.partner_id, r.status from public.appointment_requests r where r.id = p_id
$$;

-- ── grants ─────────────────────────────────────────────────────────────────────────────────────
revoke all on function
  public.ist_today(), public.clinic_apply(text, text, text, text, text), public.clinic_apply_status(),
  public.admin_partner_application_list(), public.admin_partner_application_decide(uuid, boolean, text),
  public.admin_partner_set_location(uuid, double precision, double precision),
  public.appointment_request(text, date, text, text, boolean, uuid, uuid), public.appointment_my(),
  public.appointment_cancel(uuid), public.clinic_appointments(uuid), public.clinic_appointment_decide(uuid, uuid, text, text),
  public.partner_member_ids(uuid), public.appointment_notify_info(uuid)
  from public, anon, authenticated, service_role;

grant execute on function
  public.clinic_apply(text, text, text, text, text), public.clinic_apply_status(),
  public.appointment_request(text, date, text, text, boolean, uuid, uuid), public.appointment_my(),
  public.appointment_cancel(uuid), public.clinic_appointments(uuid), public.clinic_appointment_decide(uuid, uuid, text, text)
  to authenticated;

grant execute on function
  public.ist_today(), public.admin_partner_application_list(), public.admin_partner_application_decide(uuid, boolean, text),
  public.admin_partner_set_location(uuid, double precision, double precision),
  public.partner_member_ids(uuid), public.appointment_notify_info(uuid)
  to app_system;
-- ist_today() is also called from inside the authenticated functions above, which run as their owner.
