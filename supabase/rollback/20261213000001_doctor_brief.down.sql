-- Undo 20261213000001_doctor_brief.sql. Nothing is stored by it: the brief is built on read. Links already revoked
-- by a cancellation stay revoked (the patient took the case back).
drop function if exists public.clinic_appointment_brief_source(uuid, uuid);
create or replace function public.appointment_cancel(p_id uuid)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  update public.appointment_requests
     set status = 'cancelled', decided_at = now()
   where id = p_id and patient_user_id = auth.uid() and status in ('requested', 'confirmed');
  return found;
end $$;
