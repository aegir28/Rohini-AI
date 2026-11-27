-- Undo 20261127000002_visit_slots.sql. Drops weekly windows, slot settings, closures and the patient-details table (and so every
-- stored name, age, sex and contact). Run 20261127000003's rollback first. New-style booking rows are deleted, because the
-- old status list cannot hold their statuses.
drop function if exists public.clinic_closure_set(uuid, date, boolean);
drop function if exists public.clinic_closures_get(uuid);
drop function if exists public.clinic_availability_set(uuid, jsonb);
drop function if exists public.clinic_availability_get(uuid);
drop function if exists public.clinic_booking_settings_set(uuid, integer, integer, integer, integer, integer);
drop function if exists public.clinic_booking_settings_get(uuid);
drop function if exists public.clinic_slots_for_clinic(uuid, integer);
drop function if exists public.clinic_slots_list(text, integer);
drop function if exists public.visit_slots(uuid, integer);
drop function if exists public.visit_held(uuid, timestamptz, timestamptz, uuid);
drop table if exists public.appointment_patient_details;
drop index if exists public.appointment_requests_one_pending_uidx;
drop index if exists public.appointment_requests_expiry_idx;
drop index if exists public.appointment_requests_slot_idx;
delete from public.appointment_requests where slot_start is not null;
alter table public.appointment_requests
  drop constraint if exists appointment_requests_slot_order,
  drop constraint if exists appointment_requests_slot_pair,
  drop column if exists share_expires_at, drop column if exists share_contact, drop column if exists share_brief,
  drop column if exists consent_version, drop column if exists answered_at, drop column if exists expires_at,
  drop column if exists requested_start, drop column if exists slot_end, drop column if exists slot_start;
alter table public.appointment_requests drop constraint if exists appointment_requests_status_check;
alter table public.appointment_requests add constraint appointment_requests_status_check
  check (status in ('requested', 'confirmed', 'declined', 'cancelled'));
drop table if exists public.clinic_closures;
drop table if exists public.clinic_booking_settings;
drop table if exists public.clinic_availability;
