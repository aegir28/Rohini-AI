-- Undo 20261201000001_v2_foundation.sql. The backend must be on code that does not use these objects first.
-- WARNING: this deletes every stored consent record, progress event and follow-up counter (export them first if needed);
-- chat messages themselves stay. cases.person_id goes back to nullable (the rows keep their profile).
-- consent_withdraw_all and export_my_data go back to the 20261128000001 bodies.
create or replace function public.consent_withdraw_all() returns jsonb
language plpgsql security definer set search_path = '' as $$
declare
  v_owner uuid := auth.uid();
  v_links integer;
  v_devices integer;
  v_reminders integer;
begin
  if v_owner is null then
    raise exception 'not signed in' using errcode = '28000';
  end if;
  update public.case_share_links set revoked_at = now() where owner_user_id = v_owner and revoked_at is null;
  get diagnostics v_links = row_count;
  delete from public.push_devices where owner_user_id = v_owner;
  get diagnostics v_devices = row_count;
  update public.reminder_preferences
     set channel = 'none', phone = null, consent_at = null, consent_version = null, opted_out_at = now(), updated_at = now()
   where patient_user_id = v_owner and (channel <> 'none' or phone is not null or opted_out_at is null);
  get diagnostics v_reminders = row_count;
  update public.profiles set consented_at = null, consent_version = null where user_id = v_owner;
  return jsonb_build_object('share_links_revoked', v_links, 'notice_devices_removed', v_devices,
                            'reminders_stopped', v_reminders, 'app_consent_cleared', true);
end $$;

drop function if exists public.chat_allowance_take(uuid, uuid, integer);
drop table if exists public.case_chat_allowance;
alter table public.case_chat_messages drop column if exists run_id;

drop function if exists public.analysis_event_append(uuid, text);
drop table if exists public.analysis_events;
drop function if exists app_private.analysis_events_append_only();

drop index if exists public.cases_owner_request_key_idx;
alter table public.cases drop column if exists request_key;
alter table public.cases alter column person_id drop not null;
drop trigger if exists cases_default_person on public.cases;
drop function if exists app_private.cases_default_person();

drop trigger if exists people_live_cap on public.people;
drop function if exists app_private.people_live_cap();

revoke update (tutorial_completed_at) on public.profiles from authenticated;
alter table public.profiles drop column if exists tutorial_completed_at;

drop table if exists public.consent_records;
drop function if exists app_private.consent_records_append_only();

-- export_my_data: the 20261128000001 body (no consent, progress or counter blocks).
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
    -- phones that get notices: platform and dates only, never the token
    'notice_devices', coalesce((select jsonb_agg(jsonb_build_object('platform', t.platform, 'locale', t.locale, 'created_at', t.created_at, 'last_seen_at', t.last_seen_at))
                                  from public.push_devices t where t.owner_user_id = v_owner), '[]'::jsonb),
    'activity_log', coalesce((select jsonb_agg(jsonb_build_object('at', a.at, 'action', a.action, 'target_type', a.target_type))
                                from public.audit_logs a where a.actor_user_id = v_owner), '[]'::jsonb)
  );
end $$;
