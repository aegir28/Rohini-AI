-- Undo 20261127000005_visit_gaps.sql. Deletes brief snapshots, clinic profiles and 'rescheduled' notices. Restores the bodies
-- that migrations 20261127000001 and 20261127000003 gave the changed functions.
drop function if exists public.visit_patient_reschedule(uuid, timestamptz);
drop function if exists public.partner_profiles_public(uuid[]);
drop function if exists public.clinic_profile_set(uuid, text, text, text, text[], text);
drop function if exists public.clinic_profile_get(uuid);
drop table if exists public.partner_profiles;
drop function if exists public.visit_clinic_brief(uuid, uuid, boolean);
drop function if exists public.visit_brief_snapshot_set(uuid, jsonb);

create or replace function public.visit_revoke_link(p_link uuid) returns void
language sql security definer set search_path = '' as $$
  update public.case_share_links set revoked_at = now() where id = p_link and revoked_at is null
$$;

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

drop table if exists public.visit_brief_snapshots;

drop function if exists public.notices_list(text, boolean, integer, timestamptz);
create function public.notices_list(
  p_audience text default null, p_unread_only boolean default false, p_limit integer default 30, p_before timestamptz default null
)
returns table (
  id uuid, audience text, partner_id uuid, type text, title text, body text, target_kind text, target_id uuid,
  created_at timestamptz, read_at timestamptz
)
language sql stable security definer set search_path = '' as $$
  select n.id, n.audience, n.partner_id, n.type, n.title, n.body, n.target_kind, n.target_id, n.created_at, n.read_at
    from public.notices n
   where n.user_id = auth.uid()
     and (p_audience is null or n.audience = p_audience)
     and (n.partner_id is null or n.audience = 'patient' or exists (
            select 1 from public.partner_members m where m.partner_id = n.partner_id and m.user_id = auth.uid()))
     and (not coalesce(p_unread_only, false) or n.read_at is null)
     and (p_before is null or n.created_at < p_before)
   order by n.created_at desc, n.id desc
   limit least(greatest(coalesce(p_limit, 30), 1), 100)
$$;
revoke all on function public.notices_list(text, boolean, integer, timestamptz) from public, anon, authenticated, service_role;
grant execute on function public.notices_list(text, boolean, integer, timestamptz) to authenticated;

drop trigger if exists notices_fill_params on public.notices;
drop function if exists app_private.notices_fill_params();
delete from public.notices where type = 'rescheduled';
alter table public.notices drop constraint if exists notices_type_check;
alter table public.notices add constraint notices_type_check check (type in (
  'new_request', 'confirmed', 'declined', 'proposed_other_time', 'proposal_accepted', 'proposal_declined',
  'cancelled_by_patient', 'cancelled_by_clinic', 'expired', 'share_revoked'
));
alter table public.notices drop column if exists params;

drop function if exists public.visit_my_list();
create function public.visit_my_list()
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
revoke all on function public.visit_my_list() from public, anon, authenticated, service_role;
grant execute on function public.visit_my_list() to authenticated;
