-- Visit Flow v2, part 2 of 4: real clock slots (replaces the day-part idea for new bookings) and the columns a booking needs.
--   * clinic_availability: weekly windows per clinic (for example Monday 10:00 to 13:00 and 16:00 to 19:00). A clinic that has
--     set no window has no bookable slots (the old morning/afternoon/evening requests keep working untouched).
--   * clinic_booking_settings: slot length (10, 15, 20, 30, 45 or 60 minutes), how many bookings one slot takes (default 1),
--     how far ahead patients can book, the least notice, and how long a request may wait for an answer (default 24 hours).
--     The clinic's clock is always Asia/Kolkata (no daylight saving).
--   * clinic_closures: leave days and holidays (whole days).
--   * visit_slots / clinic_slots_list: the bookable slots for the next N days. A patient never sees how many are taken.
--   * appointment_requests gains the slot (start and end), an expiry, the answer time, and the consent v2 record; its status
--     set is widened. Old rows are untouched (slot_start is null for them). The patient's details live in their own table and are
--     deleted with the request.
-- Rollback: supabase/rollback/20261127000002_visit_slots.down.sql.

create table public.clinic_availability (
  id         uuid primary key default gen_random_uuid(),
  partner_id uuid not null references public.partners (id) on delete cascade,
  weekday    smallint not null check (weekday between 0 and 6),  -- 0 = Monday ... 6 = Sunday
  start_time time not null,
  end_time   time not null,
  check (end_time > start_time)
);
create index clinic_availability_partner_idx on public.clinic_availability (partner_id, weekday);
alter table public.clinic_availability enable row level security;
alter table public.clinic_availability force row level security;
revoke all on public.clinic_availability from public, anon, authenticated, service_role;

create table public.clinic_booking_settings (
  partner_id         uuid primary key references public.partners (id) on delete cascade,
  slot_minutes       integer not null default 15 check (slot_minutes in (10, 15, 20, 30, 45, 60)),
  capacity           integer not null default 1 check (capacity between 1 and 20),
  horizon_days       integer not null default 14 check (horizon_days between 1 and 60),
  min_notice_minutes integer not null default 60 check (min_notice_minutes between 0 and 10080),
  expiry_hours       integer not null default 24 check (expiry_hours between 1 and 168),
  timezone           text not null default 'Asia/Kolkata' check (timezone = 'Asia/Kolkata'),
  updated_at         timestamptz not null default now()
);
alter table public.clinic_booking_settings enable row level security;
alter table public.clinic_booking_settings force row level security;
revoke all on public.clinic_booking_settings from public, anon, authenticated, service_role;

create table public.clinic_closures (
  partner_id uuid not null references public.partners (id) on delete cascade,
  day        date not null,
  primary key (partner_id, day)
);
alter table public.clinic_closures enable row level security;
alter table public.clinic_closures force row level security;
revoke all on public.clinic_closures from public, anon, authenticated, service_role;

-- ── the booking columns ───────────────────────────────────────────────────────────────────────
alter table public.appointment_requests drop constraint appointment_requests_status_check;
alter table public.appointment_requests add constraint appointment_requests_status_check check (status in (
  'requested', 'confirmed', 'declined', 'cancelled',
  'proposed_other_time', 'cancelled_by_patient', 'cancelled_by_clinic', 'expired', 'completed', 'no_show'
));
alter table public.appointment_requests
  add column slot_start       timestamptz,
  add column slot_end         timestamptz,
  add column requested_start  timestamptz,
  add column expires_at       timestamptz,
  add column answered_at      timestamptz,
  add column consent_version  text check (consent_version is null or consent_version ~ '^[a-z0-9._-]{1,20}$'),
  add column share_brief      boolean,
  add column share_contact    boolean,
  add column share_expires_at timestamptz,
  add constraint appointment_requests_slot_pair check ((slot_start is null) = (slot_end is null)),
  add constraint appointment_requests_slot_order check (slot_end is null or slot_end > slot_start);
create index appointment_requests_slot_idx on public.appointment_requests (partner_id, slot_start)
  where slot_start is not null and status in ('requested', 'confirmed', 'proposed_other_time');
create index appointment_requests_expiry_idx on public.appointment_requests (expires_at)
  where slot_start is not null and status in ('requested', 'proposed_other_time');
-- Hard backstop for "one waiting request per patient per clinic" (the function also checks, under a lock).
create unique index appointment_requests_one_pending_uidx on public.appointment_requests (patient_user_id, partner_id)
  where slot_start is not null and status in ('requested', 'proposed_other_time');

create table public.appointment_patient_details (
  request_id uuid primary key references public.appointment_requests (id) on delete cascade,
  name       text not null check (char_length(name) between 1 and 80),
  age        smallint not null check (age between 0 and 120),
  sex        text not null check (sex in ('female', 'male', 'other')),
  booked_for text not null default 'self' check (booked_for in ('self', 'someone_else')),
  contact    text check (contact is null or contact ~ '^\+?[0-9][0-9 -]{6,19}$')
);
alter table public.appointment_patient_details enable row level security;
alter table public.appointment_patient_details force row level security;
revoke all on public.appointment_patient_details from public, anon, authenticated, service_role;

-- ── slot generation ───────────────────────────────────────────────────────────────────────────
-- How many bookings hold the window [p_start, p_end): waiting, confirmed, or a proposed time awaiting the patient.
create or replace function public.visit_held(p_partner uuid, p_start timestamptz, p_end timestamptz, p_exclude uuid default null)
returns integer
language sql stable security definer set search_path = '' as $$
  select count(*)::int from public.appointment_requests r
   where r.partner_id = p_partner and r.slot_start is not null
     and r.status in ('requested', 'confirmed', 'proposed_other_time')
     and r.slot_start < p_end and r.slot_end > p_start
     and r.id is distinct from p_exclude
     and not (r.status in ('requested', 'proposed_other_time') and r.expires_at <= now())
$$;

-- Every slot of the next p_days days (never past the clinic's own horizon): start, end, how many hold it, its capacity.
-- Closed days, slots inside the least-notice window and slots in the past are left out.
create or replace function public.visit_slots(p_partner uuid, p_days integer default 14)
returns table (slot_start timestamptz, slot_end timestamptz, held integer, capacity integer)
language plpgsql stable security definer set search_path = '' as $$
declare
  v_min integer := 15;
  v_cap integer := 1;
  v_hor integer := 14;
  v_notice integer := 60;
begin
  select b.slot_minutes, b.capacity, b.horizon_days, b.min_notice_minutes
    into v_min, v_cap, v_hor, v_notice
    from public.clinic_booking_settings b where b.partner_id = p_partner;
  if not found then
    v_min := 15; v_cap := 1; v_hor := 14; v_notice := 60;
  end if;
  return query
    select s.st, s.st + make_interval(mins => v_min), public.visit_held(p_partner, s.st, s.st + make_interval(mins => v_min)), v_cap
      from (
        select ((d.day + g.t) at time zone 'Asia/Kolkata') as st
          from (select public.ist_today() + n as day from generate_series(0, least(greatest(coalesce(p_days, 14), 1), v_hor) - 1) n) d
          join public.clinic_availability a on a.partner_id = p_partner and a.weekday = extract(isodow from d.day)::int - 1
          cross join lateral (
            select x::time as t
              from generate_series(d.day + a.start_time, d.day + a.end_time - make_interval(mins => v_min), make_interval(mins => v_min)) x
          ) g
         where not exists (select 1 from public.clinic_closures c where c.partner_id = p_partner and c.day = d.day)
      ) s
     where s.st >= now() + make_interval(mins => v_notice)
     order by s.st;
end $$;

-- What a patient may pick at a clinic (by its code): only slots that still have room. Nothing at all for a clinic that is
-- not taking patients, so a stale code reveals nothing. It never says how many are taken.
create or replace function public.clinic_slots_list(p_code text, p_days integer default 14)
returns table (slot_start timestamptz, slot_end timestamptz)
language plpgsql stable security definer set search_path = '' as $$
declare
  v_partner uuid;
begin
  if auth.uid() is null then
    return;
  end if;
  select p.id into v_partner from public.partners p where p.code = upper(trim(p_code));
  if v_partner is null or not public.clinic_accepting(v_partner) then
    return;
  end if;
  return query select s.slot_start, s.slot_end from public.visit_slots(v_partner, p_days) s where s.held < s.capacity;
end $$;

-- The clinic's own view of its slots: with how many are held, so it can pick a time to propose.
create or replace function public.clinic_slots_for_clinic(p_partner_id uuid, p_days integer default 14)
returns table (slot_start timestamptz, slot_end timestamptz, held integer, capacity integer)
language sql stable security definer set search_path = '' as $$
  select s.slot_start, s.slot_end, s.held, s.capacity
    from public.visit_slots(p_partner_id, p_days) s
   where public.clinic_member_role(p_partner_id) is not null
$$;

-- ── a clinic's own settings (owner or doctor; staff may read) ─────────────────────────────────
create or replace function public.clinic_booking_settings_get(p_partner_id uuid)
returns table (slot_minutes integer, capacity integer, horizon_days integer, min_notice_minutes integer, expiry_hours integer, timezone text)
language sql stable security definer set search_path = '' as $$
  select coalesce(b.slot_minutes, 15), coalesce(b.capacity, 1), coalesce(b.horizon_days, 14),
         coalesce(b.min_notice_minutes, 60), coalesce(b.expiry_hours, 24), 'Asia/Kolkata'::text
    from (select 1) x
    left join public.clinic_booking_settings b on b.partner_id = p_partner_id
   where public.clinic_member_role(p_partner_id) is not null
$$;

create or replace function public.clinic_booking_settings_set(
  p_partner_id uuid, p_slot_minutes integer, p_capacity integer, p_horizon_days integer, p_min_notice_minutes integer, p_expiry_hours integer
) returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if public.clinic_member_role(p_partner_id) not in ('owner', 'doctor') then
    return false;
  end if;
  if p_slot_minutes not in (10, 15, 20, 30, 45, 60) or p_capacity not between 1 and 20 or p_horizon_days not between 1 and 60
     or p_min_notice_minutes not between 0 and 10080 or p_expiry_hours not between 1 and 168 then
    raise exception 'booking_settings_invalid' using errcode = 'VF010';
  end if;
  insert into public.clinic_booking_settings (partner_id, slot_minutes, capacity, horizon_days, min_notice_minutes, expiry_hours)
  values (p_partner_id, p_slot_minutes, p_capacity, p_horizon_days, p_min_notice_minutes, p_expiry_hours)
  on conflict (partner_id) do update
    set slot_minutes = excluded.slot_minutes, capacity = excluded.capacity, horizon_days = excluded.horizon_days,
        min_notice_minutes = excluded.min_notice_minutes, expiry_hours = excluded.expiry_hours, updated_at = now();
  perform public.visit_audit_add(auth.uid(), p_partner_id, 'settings_set', 'partner', p_partner_id);
  return true;
end $$;

create or replace function public.clinic_availability_get(p_partner_id uuid)
returns table (weekday smallint, start_time text, end_time text)
language sql stable security definer set search_path = '' as $$
  select a.weekday, to_char(a.start_time, 'HH24:MI'), to_char(a.end_time, 'HH24:MI')
    from public.clinic_availability a
   where a.partner_id = p_partner_id and public.clinic_member_role(p_partner_id) is not null
   order by a.weekday, a.start_time
$$;

-- Replaces a clinic's whole weekly pattern. p_rows is a JSON array of {weekday, start, end} ("HH:MM", India time). An empty array
-- clears it (no bookable slots). False for someone who may not. Overlapping or backwards windows are refused.
create or replace function public.clinic_availability_set(p_partner_id uuid, p_rows jsonb)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  v_row record;
  v_prev_day integer := -1;
  v_prev_end time;
begin
  if public.clinic_member_role(p_partner_id) not in ('owner', 'doctor') then
    return false;
  end if;
  if p_rows is null or jsonb_typeof(p_rows) <> 'array' or jsonb_array_length(p_rows) > 28 then
    raise exception 'availability_invalid' using errcode = 'VF011';
  end if;
  for v_row in select * from jsonb_to_recordset(p_rows) as x(weekday integer, start text, "end" text) loop
    if v_row.weekday is null or v_row.weekday not between 0 and 6
       or v_row.start !~ '^([01][0-9]|2[0-3]):[0-5][0-9]$' or v_row."end" !~ '^([01][0-9]|2[0-3]):[0-5][0-9]$'
       or v_row."end"::time <= v_row.start::time then
      raise exception 'availability_invalid' using errcode = 'VF011';
    end if;
  end loop;
  for v_row in
    select x.weekday, x.start::time as s, x."end"::time as e
      from jsonb_to_recordset(p_rows) as x(weekday integer, start text, "end" text) order by x.weekday, x.start::time
  loop
    if v_prev_day = v_row.weekday and v_row.s < v_prev_end then
      raise exception 'availability_invalid' using errcode = 'VF011';
    end if;
    v_prev_day := v_row.weekday;
    v_prev_end := v_row.e;
  end loop;
  delete from public.clinic_availability where partner_id = p_partner_id;
  insert into public.clinic_availability (partner_id, weekday, start_time, end_time)
  select p_partner_id, x.weekday::smallint, x.start::time, x."end"::time
    from jsonb_to_recordset(p_rows) as x(weekday integer, start text, "end" text);
  perform public.visit_audit_add(auth.uid(), p_partner_id, 'availability_set', 'partner', p_partner_id);
  return true;
end $$;

create or replace function public.clinic_closures_get(p_partner_id uuid)
returns table (day date)
language sql stable security definer set search_path = '' as $$
  select c.day from public.clinic_closures c
   where c.partner_id = p_partner_id and c.day >= public.ist_today() and public.clinic_member_role(p_partner_id) is not null
   order by c.day
$$;

-- Close or reopen one whole day. Bookings already made for that day are NOT cancelled: the clinic cancels or moves them itself.
-- Returns how many waiting or confirmed bookings are on that day, so the screen can warn.
create or replace function public.clinic_closure_set(p_partner_id uuid, p_day date, p_closed boolean)
returns integer
language plpgsql security definer set search_path = '' as $$
begin
  if public.clinic_member_role(p_partner_id) is null then
    return null;
  end if;
  if p_day is null or p_day < public.ist_today() or p_day > public.ist_today() + 400 then
    raise exception 'availability_invalid' using errcode = 'VF011';
  end if;
  if p_closed then
    insert into public.clinic_closures (partner_id, day) values (p_partner_id, p_day) on conflict do nothing;
  else
    delete from public.clinic_closures where partner_id = p_partner_id and day = p_day;
  end if;
  perform public.visit_audit_add(auth.uid(), p_partner_id, case when p_closed then 'day_closed' else 'day_reopened' end, 'partner', p_partner_id);
  return (select count(*)::int from public.appointment_requests r
           where r.partner_id = p_partner_id and r.slot_start is not null
             and r.status in ('requested', 'confirmed', 'proposed_other_time')
             and (r.slot_start at time zone 'Asia/Kolkata')::date = p_day);
end $$;

-- ── grants ────────────────────────────────────────────────────────────────────────────────────
revoke all on function
  public.visit_held(uuid, timestamptz, timestamptz, uuid), public.visit_slots(uuid, integer), public.clinic_slots_list(text, integer),
  public.clinic_slots_for_clinic(uuid, integer), public.clinic_booking_settings_get(uuid),
  public.clinic_booking_settings_set(uuid, integer, integer, integer, integer, integer),
  public.clinic_availability_get(uuid), public.clinic_availability_set(uuid, jsonb),
  public.clinic_closures_get(uuid), public.clinic_closure_set(uuid, date, boolean)
  from public, anon, authenticated, service_role;
grant execute on function
  public.clinic_slots_list(text, integer), public.clinic_slots_for_clinic(uuid, integer), public.clinic_booking_settings_get(uuid),
  public.clinic_booking_settings_set(uuid, integer, integer, integer, integer, integer),
  public.clinic_availability_get(uuid), public.clinic_availability_set(uuid, jsonb),
  public.clinic_closures_get(uuid), public.clinic_closure_set(uuid, date, boolean)
  to authenticated;
-- visit_held and visit_slots are internal helpers, called only from inside the functions above and in the next migration.
