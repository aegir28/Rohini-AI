-- Undo 20261201000002_v2_security_followups.sql: back to the 20261201000001 bodies (chat_allowance_take without the 20 cap and
-- the own-analysis check, the full export, the earlier cases_default_person). Roll this back BEFORE 20261201000001.down.
create or replace function public.chat_allowance_take(p_case uuid, p_run uuid, p_limit integer) returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_owner uuid := (select auth.uid());
  v_used  integer;
begin
  if v_owner is null or not exists (select 1 from public.cases c where c.id = p_case and c.owner_user_id = v_owner) then
    raise exception 'no such case' using errcode = '42501';
  end if;
  perform pg_advisory_xact_lock(hashtextextended('chat:' || p_case::text, 0));
  insert into public.case_chat_allowance (case_id, run_id, owner_user_id)
  values (p_case, coalesce(p_run, '00000000-0000-0000-0000-000000000000'::uuid), v_owner)
  on conflict do nothing;
  select a.used into v_used from public.case_chat_allowance a
   where a.case_id = p_case and a.run_id = coalesce(p_run, '00000000-0000-0000-0000-000000000000'::uuid) for update;
  if v_used >= p_limit then
    return -1;
  end if;
  update public.case_chat_allowance set used = used + 1
   where case_id = p_case and run_id = coalesce(p_run, '00000000-0000-0000-0000-000000000000'::uuid);
  return v_used + 1;
end $$;
revoke all on function public.chat_allowance_take(uuid, uuid, integer) from public, anon, service_role;
grant execute on function public.chat_allowance_take(uuid, uuid, integer) to authenticated;

create or replace function public.export_my_data() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare
  v_owner uuid := auth.uid();
begin
  if v_owner is null then
    raise exception 'not signed in' using errcode = '28000';
  end if;
  return jsonb_build_object(
    'format', 'rohini-ai-export-v1',
    'generated_at', now(),
    'account', jsonb_build_object('user_id', v_owner, 'email', (select u.email from auth.users u where u.id = v_owner)),
    'profile', coalesce((select jsonb_agg(to_jsonb(t)) from public.profiles t where t.user_id = v_owner), '[]'::jsonb),
    'people', coalesce((select jsonb_agg(to_jsonb(t)) from public.people t where t.owner_user_id = v_owner), '[]'::jsonb),
    'patients', coalesce((select jsonb_agg(to_jsonb(t)) from public.patients t where t.owner_user_id = v_owner), '[]'::jsonb),
    'cases', coalesce((select jsonb_agg(to_jsonb(t)) from public.cases t where t.owner_user_id = v_owner), '[]'::jsonb),
    'documents', coalesce((select jsonb_agg(to_jsonb(t)) from public.documents t where t.owner_user_id = v_owner), '[]'::jsonb),
    'document_pages', coalesce((select jsonb_agg(to_jsonb(t)) from public.document_pages t where t.owner_user_id = v_owner), '[]'::jsonb),
    'analysis_runs', coalesce((select jsonb_agg(to_jsonb(t)) from public.workflow_runs t where t.owner_user_id = v_owner), '[]'::jsonb),
    'analysis_steps', coalesce((select jsonb_agg(to_jsonb(t)) from public.workflow_steps t where t.owner_user_id = v_owner), '[]'::jsonb),
    'reports_and_results', coalesce((select jsonb_agg(to_jsonb(t)) from public.analysis_artifacts t where t.owner_user_id = v_owner), '[]'::jsonb),
    'medical_records', coalesce((select jsonb_agg(to_jsonb(t)) from public.medical_records t where t.owner_user_id = v_owner), '[]'::jsonb),
    'facts', coalesce((select jsonb_agg(to_jsonb(t)) from public.facts t where t.owner_user_id = v_owner), '[]'::jsonb),
    'timeline_events', coalesce((select jsonb_agg(to_jsonb(t)) from public.timeline_events t where t.owner_user_id = v_owner), '[]'::jsonb),
    'medications', coalesce((select jsonb_agg(to_jsonb(t)) from public.medications t where t.owner_user_id = v_owner), '[]'::jsonb),
    'lab_results', coalesce((select jsonb_agg(to_jsonb(t)) from public.lab_results t where t.owner_user_id = v_owner), '[]'::jsonb),
    'diagnoses', coalesce((select jsonb_agg(to_jsonb(t)) from public.diagnoses t where t.owner_user_id = v_owner), '[]'::jsonb),
    'procedures', coalesce((select jsonb_agg(to_jsonb(t)) from public.procedures t where t.owner_user_id = v_owner), '[]'::jsonb),
    'question_states', coalesce((select jsonb_agg(to_jsonb(t)) from public.question_states t where t.owner_user_id = v_owner), '[]'::jsonb),
    'evidence_reviews', coalesce((select jsonb_agg(to_jsonb(t)) from public.evidence_reviews t where t.owner_user_id = v_owner), '[]'::jsonb),
    'chat_messages', coalesce((select jsonb_agg(to_jsonb(t)) from public.case_chat_messages t where t.owner_user_id = v_owner), '[]'::jsonb),
    'share_links', coalesce((select jsonb_agg(to_jsonb(t) - 'token_hash') from public.case_share_links t where t.owner_user_id = v_owner), '[]'::jsonb),
    'share_feedback', coalesce((select jsonb_agg(to_jsonb(t)) from public.case_share_feedback t where t.owner_user_id = v_owner), '[]'::jsonb),
    'share_fact_checks', coalesce((select jsonb_agg(to_jsonb(t)) from public.case_share_fact_checks t where t.owner_user_id = v_owner), '[]'::jsonb),
    'share_fact_reviews', coalesce((select jsonb_agg(to_jsonb(t)) from public.case_share_fact_reviews t where t.owner_user_id = v_owner), '[]'::jsonb),
    'appointments', coalesce((select jsonb_agg(to_jsonb(t)) from public.appointment_requests t where t.patient_user_id = v_owner), '[]'::jsonb),
    'reminder_preferences', coalesce((select jsonb_agg(to_jsonb(t)) from public.reminder_preferences t where t.patient_user_id = v_owner), '[]'::jsonb),
    'clinic_code_redemptions', coalesce((select jsonb_agg(to_jsonb(t)) from public.partner_redemptions t where t.owner_user_id = v_owner), '[]'::jsonb),
    'clinic_leads', coalesce((select jsonb_agg(to_jsonb(t)) from public.partner_leads t where t.owner_user_id = v_owner), '[]'::jsonb),
    'clinic_reports', coalesce((select jsonb_agg(to_jsonb(t)) from public.partner_reports t where t.owner_user_id = v_owner), '[]'::jsonb),
    'clinic_applications', coalesce((select jsonb_agg(to_jsonb(t)) from public.partner_applications t where t.applicant_user_id = v_owner), '[]'::jsonb),
    'clinic_memberships', coalesce((select jsonb_agg(to_jsonb(t)) from public.partner_members t where t.user_id = v_owner), '[]'::jsonb),
    'credit_orders', coalesce((select jsonb_agg(to_jsonb(t)) from public.credit_orders t where t.owner_user_id = v_owner), '[]'::jsonb),
    'credit_ledger', coalesce((select jsonb_agg(to_jsonb(t)) from public.credit_ledger t where t.owner_user_id = v_owner), '[]'::jsonb),
    'ai_usage', coalesce((select jsonb_agg(to_jsonb(t)) from public.model_usage t where t.owner_user_id = v_owner), '[]'::jsonb),
    'report_downloads', coalesce((select jsonb_agg(to_jsonb(t)) from public.report_downloads t where t.user_id = v_owner), '[]'::jsonb),
    'error_reports_filed', coalesce((select jsonb_agg(to_jsonb(t)) from public.error_reports t where t.reporter_user_id = v_owner), '[]'::jsonb),
    'sample_ratings_given', coalesce((select jsonb_agg(to_jsonb(t)) from public.sample_ratings t where t.rater_user_id = v_owner), '[]'::jsonb),
    'support_tickets', coalesce((select jsonb_agg(to_jsonb(t)) from public.support_tickets t where t.owner_user_id = v_owner), '[]'::jsonb),
    'consent_records', coalesce((select jsonb_agg(to_jsonb(t)) from public.consent_records t where t.account_id = v_owner), '[]'::jsonb),
    'progress_events', coalesce((select jsonb_agg(to_jsonb(t)) from public.analysis_events t where t.owner_user_id = v_owner), '[]'::jsonb),
    'follow_up_counters', coalesce((select jsonb_agg(to_jsonb(t)) from public.case_chat_allowance t where t.owner_user_id = v_owner), '[]'::jsonb),
    -- phones that get notices: platform and dates only, never the token
    'notice_devices', coalesce((select jsonb_agg(jsonb_build_object('platform', t.platform, 'locale', t.locale, 'created_at', t.created_at, 'last_seen_at', t.last_seen_at))
                                  from public.push_devices t where t.owner_user_id = v_owner), '[]'::jsonb),
    'activity_log', coalesce((select jsonb_agg(jsonb_build_object('at', a.at, 'action', a.action, 'target_type', a.target_type))
                                from public.audit_logs a where a.actor_user_id = v_owner), '[]'::jsonb)
  );
end $$;

create or replace function app_private.cases_default_person() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if new.person_id is null then
    select pe.id into new.person_id from public.people pe
     where pe.owner_user_id = new.owner_user_id and pe.relation = 'self' and pe.deleted_at is null;
  end if;
  if new.person_id is null then
    insert into public.people (owner_user_id, display_name, relation, sex, age_years, age_months, age_updated_at)
    select p.user_id, 'Me', 'self', p.patient_sex, p.patient_age_years, p.patient_age_months,
           case when p.patient_age_years is null then null else now() end
      from public.profiles p where p.user_id = new.owner_user_id
    on conflict do nothing;
    select pe.id into new.person_id from public.people pe
     where pe.owner_user_id = new.owner_user_id and pe.relation = 'self' and pe.deleted_at is null;
  end if;
  return new;
end $$;
