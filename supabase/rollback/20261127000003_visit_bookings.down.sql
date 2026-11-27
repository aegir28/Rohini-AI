-- Undo 20261127000003_visit_bookings.sql. Drops the clinic blocks and every new-style function. appointment_cancel and
-- clinic_appointment_decide go back to their 20261122000001 bodies. New-style bookings stay in appointment_requests (until
-- 20261127000002 is rolled back too).
drop function if exists public.admin_booking_health(integer);
drop function if exists public.visit_details_purge(integer, integer);
drop function if exists public.visit_expire_sweep();
create or replace function public.appointment_cancel(p_id uuid)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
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
  update public.appointment_requests
     set status = p_status, reply_note = nullif(left(trim(coalesce(p_reply, '')), 200), ''), decided_at = now()
   where id = p_id and partner_id = p_partner_id and status = 'requested' and preferred_date >= public.ist_today();
  return found;
end $$;
drop function if exists public.clinic_blocks_list(uuid);
drop function if exists public.clinic_patient_block(uuid, uuid, boolean);
drop function if exists public.visit_share_revoke(uuid);
drop function if exists public.visit_shares_list();
drop function if exists public.visit_clinic_list(uuid, text, timestamptz, timestamptz, integer);
drop function if exists public.visit_my_list();
drop function if exists public.visit_patient_respond(uuid, boolean);
drop function if exists public.visit_patient_cancel(uuid);
drop function if exists public.visit_clinic_attendance(uuid, uuid, text);
drop function if exists public.visit_clinic_cancel(uuid, uuid, text);
drop function if exists public.visit_clinic_propose(uuid, uuid, timestamptz, text);
drop function if exists public.visit_clinic_decide(uuid, uuid, text, text);
drop function if exists public.visit_request(text, timestamptz, boolean, text, boolean, boolean, integer, text, integer, text, text, text, uuid, uuid);
drop table if exists public.clinic_patient_blocks;
drop function if exists public.visit_revoke_link(uuid);
drop function if exists public.visit_lock_clinic(uuid);
drop function if exists public.visit_fmt(timestamptz);
drop function if exists public.visit_part_of_day(timestamptz);
