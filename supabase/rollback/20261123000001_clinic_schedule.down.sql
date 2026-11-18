-- Undo 20261123000001_clinic_schedule.sql. Drops each clinic's schedule and every attendance mark and reminder stamp.
drop function if exists public.appointment_reminder_mark(uuid);
drop function if exists public.appointment_reminders_due();
drop function if exists public.clinic_appointment_attendance(uuid, uuid, text);
drop function if exists public.clinic_appointments(uuid);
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
revoke all on function public.clinic_appointments(uuid) from public, anon, authenticated, service_role;
grant execute on function public.clinic_appointments(uuid) to authenticated;
drop function if exists public.clinic_open_slots(text);
drop function if exists public.clinic_schedule_set(uuid, jsonb);
drop function if exists public.clinic_schedule_get(uuid);
-- appointment_request goes back to 20261122000001's body by re-applying that function (it has no slot check).
drop function if exists public.clinic_slot_open(uuid, date, text);
drop index if exists public.appointment_requests_reminder_idx;
alter table public.appointment_requests drop column if exists reminder_sent_at, drop column if exists attendance_at, drop column if exists attendance;
drop table if exists public.clinic_schedule;
