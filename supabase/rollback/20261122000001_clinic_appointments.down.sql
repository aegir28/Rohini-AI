-- Undo 20261122000001_clinic_appointments.sql. Drops applications and appointment requests (their data goes with them).
drop function if exists public.appointment_notify_info(uuid);
drop function if exists public.partner_member_ids(uuid);
drop function if exists public.clinic_appointment_decide(uuid, uuid, text, text);
drop function if exists public.clinic_appointments(uuid);
drop function if exists public.appointment_cancel(uuid);
drop function if exists public.appointment_my();
drop function if exists public.appointment_request(text, date, text, text, boolean, uuid, uuid);
drop function if exists public.ist_today();
drop table if exists public.appointment_requests;
drop function if exists public.admin_partner_set_location(uuid, double precision, double precision);
drop function if exists public.admin_partner_application_decide(uuid, boolean, text);
drop function if exists public.admin_partner_application_list();
drop function if exists public.clinic_apply_status();
drop function if exists public.clinic_apply(text, text, text, text, text);
drop table if exists public.partner_applications;
