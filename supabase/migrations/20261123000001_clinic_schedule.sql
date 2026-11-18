-- The clinic's day: when it takes appointments, who came, and the day-before reminder. This is what makes a clinic open the app
-- every morning (the lesson of Practo Ray: the schedule and the reminders are the daily habit, not the listing).
--   * clinic_schedule: for each weekday and part of the day (morning, afternoon, evening) how many requests a clinic will take.
--     A clinic that has set nothing is open every day (the behaviour before this migration). Once it sets a schedule, only the
--     parts of the day it opened (capacity above zero) can be requested, and a part of the day that is full cannot.
--   * clinic_open_slots: what a patient may pick, for the next 14 days. It never says how many are taken.
--   * appointment_request now refuses a closed or full part of the day (PT014).
--   * attendance: a clinic marks a confirmed appointment "came" or "did not come" once its day has come.
--   * reminders: the backend's system role can list confirmed appointments for tomorrow that have not been reminded and mark
--     each as reminded, so a push notice goes out once, the day before.
-- Rollback: supabase/rollback/20261123000001_clinic_schedule.down.sql.

create table public.clinic_schedule (
  partner_id uuid not null references public.partners (id) on delete cascade,
  weekday    smallint not null check (weekday between 0 and 6),  -- 0 = Monday ... 6 = Sunday
  slot       text not null check (slot in ('morning', 'afternoon', 'evening')),
  capacity   integer not null check (capacity between 0 and 200),
  primary key (partner_id, weekday, slot)
);
alter table public.clinic_schedule enable row level security;
alter table public.clinic_schedule force row level security;
revoke all on public.clinic_schedule from public, anon, authenticated, service_role;

alter table public.appointment_requests
  add column attendance    text check (attendance is null or attendance in ('came', 'no_show')),
  add column attendance_at timestamptz,
  add column reminder_sent_at timestamptz;
create index appointment_requests_reminder_idx on public.appointment_requests (preferred_date)
  where status = 'confirmed' and reminder_sent_at is null;

-- Whether one part of one day can still take a request. No schedule set: open. Otherwise the capacity set for that weekday and
-- part of the day, minus the requests waiting or confirmed for it.
create or replace function public.clinic_slot_open(p_partner uuid, p_date date, p_slot text)
returns boolean
language sql stable security definer set search_path = '' as $$
  select case
    when not exists (select 1 from public.clinic_schedule s where s.partner_id = p_partner) then true
    else coalesce(
      (select s.capacity from public.clinic_schedule s
        where s.partner_id = p_partner and s.weekday = extract(isodow from p_date)::int - 1 and s.slot = p_slot), 0
    ) > (
      select count(*) from public.appointment_requests r
       where r.partner_id = p_partner and r.preferred_date = p_date and r.slot = p_slot and r.status in ('requested', 'confirmed')
    )
  end
$$;

create or replace function public.clinic_schedule_get(p_partner_id uuid)
returns table (weekday smallint, slot text, capacity integer)
language sql stable security definer set search_path = '' as $$
  select s.weekday, s.slot, s.capacity
    from public.clinic_schedule s
   where s.partner_id = p_partner_id and public.clinic_is_member(p_partner_id)
   order by s.weekday, case s.slot when 'morning' then 1 when 'afternoon' then 2 else 3 end
$$;

-- Replaces a clinic's whole schedule. p_rows is a JSON array of {weekday, slot, capacity}. An empty array clears it (open every
-- day). False for a non-member. Anything out of range is refused.
create or replace function public.clinic_schedule_set(p_partner_id uuid, p_rows jsonb)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  v_row record;
begin
  if not public.clinic_is_member(p_partner_id) then
    return false;
  end if;
  if p_rows is null or jsonb_typeof(p_rows) <> 'array' or jsonb_array_length(p_rows) > 21 then
    raise exception 'schedule_invalid' using errcode = 'PT015';
  end if;
  for v_row in select * from jsonb_to_recordset(p_rows) as x(weekday integer, slot text, capacity integer) loop
    if v_row.weekday is null or v_row.weekday not between 0 and 6
       or v_row.slot is null or v_row.slot not in ('morning', 'afternoon', 'evening')
       or v_row.capacity is null or v_row.capacity not between 0 and 200 then
      raise exception 'schedule_invalid' using errcode = 'PT015';
    end if;
  end loop;
  delete from public.clinic_schedule where partner_id = p_partner_id;
  insert into public.clinic_schedule (partner_id, weekday, slot, capacity)
  select p_partner_id, x.weekday::smallint, x.slot, x.capacity
    from jsonb_to_recordset(p_rows) as x(weekday integer, slot text, capacity integer)
  on conflict (partner_id, weekday, slot) do update set capacity = excluded.capacity;
  return true;
end $$;

-- What a patient may pick at a clinic: the next 14 days, each part of the day open or not. Nothing for a clinic that is not taking
-- patients (so a stale code reveals nothing). It never says how many are taken.
create or replace function public.clinic_open_slots(p_code text)
returns table (day date, slot text, is_open boolean)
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
  return query
    select d.day, s.slot, public.clinic_slot_open(v_partner, d.day, s.slot)
      from (select public.ist_today() + g as day from generate_series(0, 13) g) d
      cross join (values ('morning'), ('afternoon'), ('evening')) as s(slot)
     order by d.day, case s.slot when 'morning' then 1 when 'afternoon' then 2 else 3 end;
end $$;

-- The request itself now refuses a closed or full part of the day. Everything else is as in 20261122000001.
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
  if not public.clinic_slot_open(v_partner, p_date, p_slot) then
    raise exception 'appointment_slot_unavailable' using errcode = 'PT014';
  end if;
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

-- A clinic's requests now carry attendance. The return type changes, so the old function is dropped first.
drop function if exists public.clinic_appointments(uuid);
create or replace function public.clinic_appointments(p_partner_id uuid)
returns table (
  id uuid, preferred_date date, slot text, patient_label text, is_new_patient boolean, status text,
  reply_note text, link_id uuid, created_at timestamptz, attendance text
)
language sql stable security definer set search_path = '' as $$
  select r.id, r.preferred_date, r.slot, r.patient_label, r.is_new_patient,
         case when r.status = 'requested' and r.preferred_date < public.ist_today() then 'expired' else r.status end,
         r.reply_note, r.link_id, r.created_at, r.attendance
    from public.appointment_requests r
   where r.partner_id = p_partner_id and public.clinic_is_member(p_partner_id)
   order by (r.status = 'requested' and r.preferred_date >= public.ist_today()) desc,
            case when r.status = 'requested' then r.preferred_date end asc,
            r.created_at desc
   limit 200
$$;

-- "Came" or "did not come", for a confirmed appointment whose day has come. False (never an error) for a non-member, an unknown
-- request, one that is not confirmed, or one whose day has not come.
create or replace function public.clinic_appointment_attendance(p_partner_id uuid, p_id uuid, p_attendance text)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if p_attendance not in ('came', 'no_show') then
    raise exception 'attendance_invalid' using errcode = 'PT016';
  end if;
  if not public.clinic_is_member(p_partner_id) then
    return false;
  end if;
  update public.appointment_requests
     set attendance = p_attendance, attendance_at = now()
   where id = p_id and partner_id = p_partner_id and status = 'confirmed' and preferred_date <= public.ist_today();
  return found;
end $$;

-- ── reminders, for the backend's system role ──────────────────────────────────────────────────
create or replace function public.appointment_reminders_due()
returns table (id uuid, patient_user_id uuid)
language sql stable security definer set search_path = '' as $$
  select r.id, r.patient_user_id
    from public.appointment_requests r
   where r.status = 'confirmed' and r.reminder_sent_at is null and r.preferred_date = public.ist_today() + 1
   order by r.created_at
   limit 500
$$;

create or replace function public.appointment_reminder_mark(p_id uuid)
returns void
language sql security definer set search_path = '' as $$
  update public.appointment_requests set reminder_sent_at = now() where id = p_id and reminder_sent_at is null
$$;

-- ── grants ────────────────────────────────────────────────────────────────────────────────────
revoke all on function
  public.clinic_slot_open(uuid, date, text), public.clinic_schedule_get(uuid), public.clinic_schedule_set(uuid, jsonb),
  public.clinic_open_slots(text), public.clinic_appointments(uuid), public.clinic_appointment_attendance(uuid, uuid, text),
  public.appointment_reminders_due(), public.appointment_reminder_mark(uuid)
  from public, anon, authenticated, service_role;
revoke all on function public.appointment_request(text, date, text, text, boolean, uuid, uuid)
  from public, anon, authenticated, service_role;

grant execute on function
  public.clinic_schedule_get(uuid), public.clinic_schedule_set(uuid, jsonb), public.clinic_open_slots(text),
  public.clinic_appointments(uuid), public.clinic_appointment_attendance(uuid, uuid, text),
  public.appointment_request(text, date, text, text, boolean, uuid, uuid)
  to authenticated;
grant execute on function public.appointment_reminders_due(), public.appointment_reminder_mark(uuid) to app_system;
-- clinic_slot_open is an internal helper, called only from inside the functions above.
