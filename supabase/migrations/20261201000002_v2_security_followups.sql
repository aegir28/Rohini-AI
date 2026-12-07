-- Rohini AI 2.0 security follow-ups (an independent review of 20261201000001). Never edits the earlier migration.
--
--   1. chat_allowance_take: the follow-up limit the caller passes is capped at 20 in the database (a caller can ask for fewer,
--      never more), and the analysis (run) must be one of THIS case's own analyses. Why not "revoke from authenticated": the
--      backend's user path runs every request as `authenticated` (SET ROLE from the app_backend login, so row-level security
--      sees the caller), so the function must stay callable by that role; the safe fix is to bound what the caller may choose.
--   2. export_my_data: still everything the person owns (profile, people, cases, documents, consent history, chat and counters,
--      credits, patient-visible reports ...), but NOT the internal pipeline workings: processing steps and run records,
--      specialist / synthesis / trace artifacts, model and provider usage. See docs/v2/data-export-scope.md (an owner / legal
--      decision, flagged there).
--   3. cases_default_person: a case is never left without a profile just because the owner has no profiles row (the row is
--      created first). Pre-flight for the NOT NULL step of 20261201000001: supabase/ops/v2_foundation_preflight.sql (run it
--      BEFORE applying 20261201000001 anywhere it is not yet applied) and supabase/ops/v2_foundation_backfill_profiles.sql.

-- ── 1. follow-up allowance ────────────────────────────────────────────────────────────────────────
create or replace function public.chat_allowance_take(p_case uuid, p_run uuid, p_limit integer) returns integer
language plpgsql security definer set search_path = '' as $$
declare
  -- 20 is the product's follow-ups per analysis; the caller may ask for a lower limit, never a higher one
  v_limit integer := least(greatest(coalesce(p_limit, 20), 1), 20);
  v_owner uuid := (select auth.uid());
  v_run   uuid := coalesce(p_run, '00000000-0000-0000-0000-000000000000'::uuid);
  v_used  integer;
begin
  if v_owner is null or not exists (select 1 from public.cases c where c.id = p_case and c.owner_user_id = v_owner) then
    raise exception 'no such case' using errcode = '42501';
  end if;
  -- A client cannot mint a fresh allowance by naming an analysis that is not this case's own (nil = "not known", allowed).
  if v_run <> '00000000-0000-0000-0000-000000000000'::uuid and not exists (
       select 1 from public.workflow_runs r
        where r.id = v_run and r.case_id = p_case and r.owner_user_id = v_owner and r.definition = 'case_analysis') then
    raise exception 'no such analysis' using errcode = '42501';
  end if;
  perform pg_advisory_xact_lock(hashtextextended('chat:' || p_case::text, 0));
  insert into public.case_chat_allowance (case_id, run_id, owner_user_id)
  values (p_case, v_run, v_owner)
  on conflict do nothing;
  select a.used into v_used from public.case_chat_allowance a
   where a.case_id = p_case and a.run_id = v_run for update;
  if v_used >= v_limit then
    return -1;
  end if;
  update public.case_chat_allowance set used = used + 1 where case_id = p_case and run_id = v_run;
  return v_used + 1;
end $$;
revoke all on function public.chat_allowance_take(uuid, uuid, integer) from public, anon, service_role;
grant execute on function public.chat_allowance_take(uuid, uuid, integer) to authenticated;

-- ── 2. data export without the internal workings ──────────────────────────────────────────────────
-- The 20261201000001 body minus analysis_runs, analysis_steps and ai_usage, and with reports_and_results limited to the
-- patient-visible report kinds (an allow-list: a new internal artifact kind is NOT exported until someone adds it).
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
    'not_included', jsonb_build_array('internal analysis workings: processing steps and run records, specialist, synthesis and trace records, model and provider usage'),
    'generated_at', now(),
    'account', jsonb_build_object('user_id', v_owner, 'email', (select u.email from auth.users u where u.id = v_owner)),
    'profile', coalesce((select jsonb_agg(to_jsonb(t)) from public.profiles t where t.user_id = v_owner), '[]'::jsonb),
    'people', coalesce((select jsonb_agg(to_jsonb(t)) from public.people t where t.owner_user_id = v_owner), '[]'::jsonb),
    'patients', coalesce((select jsonb_agg(to_jsonb(t)) from public.patients t where t.owner_user_id = v_owner), '[]'::jsonb),
    'cases', coalesce((select jsonb_agg(to_jsonb(t)) from public.cases t where t.owner_user_id = v_owner), '[]'::jsonb),
    'documents', coalesce((select jsonb_agg(to_jsonb(t)) from public.documents t where t.owner_user_id = v_owner), '[]'::jsonb),
    'document_pages', coalesce((select jsonb_agg(to_jsonb(t)) from public.document_pages t where t.owner_user_id = v_owner), '[]'::jsonb),
    'reports_and_results', coalesce((select jsonb_agg(to_jsonb(t)) from public.analysis_artifacts t where t.owner_user_id = v_owner and t.kind in ('case_report', 'report', 'questions')), '[]'::jsonb),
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

-- ── 3. a case always finds (or makes) its owner's profile ─────────────────────────────────────────
create or replace function app_private.cases_default_person() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if new.person_id is null then
    select pe.id into new.person_id from public.people pe
     where pe.owner_user_id = new.owner_user_id and pe.relation = 'self' and pe.deleted_at is null;
  end if;
  if new.person_id is null then
    -- an owner with no profiles row (it is normally made at sign-up) gets one first, so the case is never left unbound
    insert into public.profiles (user_id) values (new.owner_user_id) on conflict (user_id) do nothing;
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
revoke all on function app_private.cases_default_person() from public;
