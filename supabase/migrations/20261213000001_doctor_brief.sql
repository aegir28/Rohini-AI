-- Doctor brief: once a clinic CONFIRMS an appointment that carries a case, its members can read a short brief of
-- that case. One new function, and appointment_cancel now also takes the shared case back. Rollback:
-- supabase/rollback/20261213000001_doctor_brief.down.sql.
--
--   * clinic_appointment_brief_source returns the frozen case report of the attached run plus the few facts about
--     the person a doctor needs (age, sex, pregnancy): never a name, never a contact. The backend turns this into
--     the brief (app/casemodel/doctor_brief.py, plain code, no model call) and removes other clinicians' and
--     facilities' names.
--   * Only a member of the clinic, only for its own appointment, only while the appointment is CONFIRMED, and only
--     while the patient's share link is still valid (not revoked by the patient, not expired). Anyone else, and
--     every other state, gets zero rows: the same answer as "no such appointment", so nothing is confirmed.
--   * Cancelling an appointment takes the shared case back (the link is revoked), unless another waiting or
--     confirmed appointment at the same clinic still uses it. The patient is told so when they book.
--   * Opening the brief counts as opening the case (case_share_links.view_count), so the clinic's own numbers
--     (clinic_stats.opened) and the patient's view of their links stay true.

create or replace function public.clinic_appointment_brief_source(p_partner_id uuid, p_id uuid)
returns table (
  case_report jsonb, age_years integer, sex text, pregnant boolean, preferred_date date, slot text
)
language plpgsql security definer set search_path = '' as $$
declare
  v_link uuid;
  v_run uuid;
  v_case uuid;
  v_date date;
  v_slot text;
begin
  if not public.clinic_is_member(p_partner_id) then
    return;
  end if;
  select r.link_id, r.preferred_date, r.slot into v_link, v_date, v_slot
    from public.appointment_requests r
   where r.id = p_id and r.partner_id = p_partner_id and r.status = 'confirmed' and r.link_id is not null;
  if v_link is null then
    return;
  end if;
  update public.case_share_links l
     set view_count = l.view_count + 1, last_viewed_at = now()
   where l.id = v_link and l.partner_id = p_partner_id and l.revoked_at is null and l.expires_at > now()
  returning l.run_id, l.case_id into v_run, v_case;
  if not found then
    return;
  end if;
  return query
    select a.payload,
           coalesce(
             case when pe.date_of_birth is not null
                  then extract(year from age(public.ist_today(), pe.date_of_birth))::integer end,
             pe.age_years::integer,
             pa.age_years::integer
           ),
           coalesce(pe.sex, pa.sex),
           case pe.pregnancy_status when 'pregnant' then true when 'not_pregnant' then false else null end,
           v_date,
           v_slot
      from public.analysis_artifacts a
      join public.cases c on c.id = v_case
      left join public.people pe on pe.id = c.person_id and pe.owner_user_id = c.owner_user_id
      left join public.patients pa on pa.id = c.patient_id
     where a.run_id = v_run and a.kind = 'case_report'
     limit 1;
end $$;

revoke all on function public.clinic_appointment_brief_source(uuid, uuid) from public, anon, authenticated, service_role;
grant execute on function public.clinic_appointment_brief_source(uuid, uuid) to authenticated;

-- The patient cancels: the request, and the case it shared (unless another live request at that clinic uses it).
create or replace function public.appointment_cancel(p_id uuid)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  v_link uuid;
begin
  update public.appointment_requests
     set status = 'cancelled', decided_at = now()
   where id = p_id and patient_user_id = auth.uid() and status in ('requested', 'confirmed')
  returning link_id into v_link;
  if not found then
    return false;
  end if;
  if v_link is not null and not exists (
    select 1 from public.appointment_requests r where r.link_id = v_link and r.status in ('requested', 'confirmed')
  ) then
    update public.case_share_links
       set revoked_at = now()
     where id = v_link and owner_user_id = auth.uid() and revoked_at is null;
  end if;
  return true;
end $$;
