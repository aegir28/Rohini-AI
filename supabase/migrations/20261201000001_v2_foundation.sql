-- Rohini AI 2.0 foundation (additive, forward-only). Rollback: supabase/rollback/20261201000001_v2_foundation.down.sql.
--   1. consent_records     one-time, versioned, per-account consent (append-only, owner-only RLS).
--   2. profiles.tutorial_completed_at   the tutorial is shown once per account and can be replayed.
--   3. people (profiles)   a database cap of five LIVE profiles per account (owner + 4), race-safe.
--   4. cases.person_id     NOT NULL (a case always belongs to one profile of the same account; composite FK already
--                          exists). A BEFORE INSERT trigger defaults it to the owner's own profile, so no code path
--                          can create an unbound case. cases.request_key makes case creation idempotent.
--   5. analysis_events     the patient-safe progress feed: generic stage codes only, owner-readable, written only by
--                          the SECURITY DEFINER function below (system path), idempotent and monotonic per run.
--   6. case_chat_allowance the 20-follow-up counter, one row per (case, analysis), incremented by a SECURITY DEFINER
--                          function in the same transaction as the question; clients cannot write it.
-- Documents, runs, steps, artifacts and chat messages are already bound to their case by composite foreign keys
-- (case_id, owner_user_id), so they are bound to the profile through the case. Nothing here weakens a grant.

-- ── 1. consent records ────────────────────────────────────────────────────────────────────────────
create table public.consent_records (
  id             uuid primary key default gen_random_uuid(),
  account_id     uuid not null default auth.uid() references auth.users (id) on delete cascade,
  version        text not null check (version ~ '^[A-Za-z0-9._-]{1,40}$'),
  policy_version text not null check (policy_version ~ '^[A-Za-z0-9._-]{1,40}$'),
  scope          text not null default 'account' check (scope in ('account')),
  accepted_at    timestamptz not null default now(),
  -- Set only by consent_withdraw_all(): a withdrawn consent no longer counts, so the consent screen shows again.
  withdrawn_at   timestamptz
);
-- One LIVE record per (account, scope, version); a withdrawn one stays as history and a new acceptance is a new row.
create unique index consent_records_once on public.consent_records (account_id, scope, version, policy_version)
  where withdrawn_at is null;
create index consent_records_account_idx on public.consent_records (account_id, scope, accepted_at desc);

create or replace function app_private.consent_records_append_only() returns trigger
language plpgsql set search_path = '' as $$
begin
  -- The one allowed change: stamping a withdrawal, once.
  if old.withdrawn_at is null and new.withdrawn_at is not null
     and (new.id, new.account_id, new.version, new.policy_version, new.scope, new.accepted_at)
         is not distinct from (old.id, old.account_id, old.version, old.policy_version, old.scope, old.accepted_at) then
    return new;
  end if;
  raise exception 'consent_records is append-only' using errcode = '42501';
end $$;
revoke all on function app_private.consent_records_append_only() from public;
create trigger consent_records_no_update before update on public.consent_records
  for each row execute function app_private.consent_records_append_only();

alter table public.consent_records enable row level security;
alter table public.consent_records force row level security;
revoke all on public.consent_records from public, anon, authenticated, service_role;
grant select on public.consent_records to authenticated;
-- accepted_at is set by the server clock: a client cannot back-date a consent.
grant insert (account_id, version, policy_version, scope) on public.consent_records to authenticated;
create policy consent_records_select_own on public.consent_records for select to authenticated
  using (account_id = (select auth.uid()));
create policy consent_records_insert_own on public.consent_records for insert to authenticated
  with check (account_id = (select auth.uid()));

-- ── 2. tutorial flag ──────────────────────────────────────────────────────────────────────────────
alter table public.profiles add column if not exists tutorial_completed_at timestamptz;
grant update (tutorial_completed_at) on public.profiles to authenticated;

-- ── 3. at most five live profiles per account ─────────────────────────────────────────────────────
create or replace function app_private.people_live_cap() returns trigger
language plpgsql set search_path = '' as $$
begin
  -- One inserter per account at a time, so two concurrent requests cannot both pass the count.
  perform pg_advisory_xact_lock(hashtextextended('people:' || new.owner_user_id::text, 0));
  if new.deleted_at is null
     and (select count(*) from public.people p where p.owner_user_id = new.owner_user_id and p.deleted_at is null) >= 5 then
    raise exception 'profile_limit: at most five profiles per account' using errcode = '23514';
  end if;
  return new;
end $$;
revoke all on function app_private.people_live_cap() from public;
create trigger people_live_cap before insert on public.people
  for each row execute function app_private.people_live_cap();

-- ── 4. a case always belongs to one profile; idempotent creation ──────────────────────────────────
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
revoke all on function app_private.cases_default_person() from public;
create trigger cases_default_person before insert on public.cases
  for each row execute function app_private.cases_default_person();

-- Backfill: any case still without a profile joins its owner's own profile (made from the saved profile if missing).
insert into public.people (owner_user_id, display_name, relation, sex, age_years, age_months, age_updated_at)
select p.user_id, 'Me', 'self', p.patient_sex, p.patient_age_years, p.patient_age_months,
       case when p.patient_age_years is null then null else now() end
  from public.profiles p
 where exists (select 1 from public.cases c where c.owner_user_id = p.user_id and c.person_id is null)
   and not exists (select 1 from public.people x
                    where x.owner_user_id = p.user_id and x.relation = 'self' and x.deleted_at is null);
alter table public.cases disable trigger cases_set_updated_at;
update public.cases c set person_id = pe.id
  from public.people pe
 where pe.owner_user_id = c.owner_user_id and pe.relation = 'self' and pe.deleted_at is null and c.person_id is null;
alter table public.cases enable trigger cases_set_updated_at;
alter table public.cases alter column person_id set not null;

alter table public.cases add column if not exists request_key text
  check (request_key is null or request_key ~ '^[A-Za-z0-9_.:-]{8,128}$');
create unique index cases_owner_request_key_idx on public.cases (owner_user_id, request_key) where request_key is not null;

-- ── 5. patient-safe progress feed ─────────────────────────────────────────────────────────────────
create table public.analysis_events (
  id            uuid primary key default gen_random_uuid(),
  run_id        uuid not null,
  case_id       uuid not null,
  owner_user_id uuid not null,
  seq           integer not null check (seq >= 1),
  -- Generic, patient-safe codes only. Internal stage names never reach this table.
  stage_code    text not null check (stage_code in ('received', 'history', 'review', 'connect', 'prepare', 'ready', 'failed')),
  at            timestamptz not null default now(),
  constraint analysis_events_run_fk foreign key (run_id, case_id, owner_user_id)
    references public.workflow_runs (id, case_id, owner_user_id) on delete cascade,
  constraint analysis_events_run_seq_key unique (run_id, seq),
  constraint analysis_events_run_code_key unique (run_id, stage_code)
);
create index analysis_events_case_idx on public.analysis_events (case_id, at);

create or replace function app_private.analysis_events_append_only() returns trigger
language plpgsql set search_path = '' as $$
begin
  raise exception 'analysis_events is append-only' using errcode = '42501';
end $$;
revoke all on function app_private.analysis_events_append_only() from public;
create trigger analysis_events_no_update before update on public.analysis_events
  for each row execute function app_private.analysis_events_append_only();

alter table public.analysis_events enable row level security;
alter table public.analysis_events force row level security;
revoke all on public.analysis_events from public, anon, authenticated, service_role;
grant select on public.analysis_events to authenticated;
create policy analysis_events_select_own on public.analysis_events for select to authenticated
  using (owner_user_id = (select auth.uid()));

-- Appends one generic stage code to a run's feed. Idempotent (a code is stored once per run), monotonic (a code that is
-- not later than the newest one stored is ignored, so a resumed run or a parallel stage cannot move progress back)
-- and final (nothing follows `ready` or `failed`). Returns the new seq, or 0 when nothing was appended.
create or replace function public.analysis_event_append(p_run uuid, p_stage_code text) returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_run   record;
  v_codes text[] := array['received', 'history', 'review', 'connect', 'prepare', 'ready'];
  v_rank  integer;
  v_max   integer;
  v_seq   integer;
begin
  if p_stage_code is null or (p_stage_code <> 'failed' and array_position(v_codes, p_stage_code) is null) then
    raise exception 'unknown stage code' using errcode = '22023';
  end if;
  select r.id, r.case_id, r.owner_user_id into v_run from public.workflow_runs r where r.id = p_run;
  if not found then
    return 0;
  end if;
  perform pg_advisory_xact_lock(hashtextextended('analysis_events:' || p_run::text, 0));
  if exists (select 1 from public.analysis_events e where e.run_id = p_run and e.stage_code in ('ready', 'failed')) then
    return 0;
  end if;
  if p_stage_code <> 'failed' then
    v_rank := array_position(v_codes, p_stage_code);
    select coalesce(max(array_position(v_codes, e.stage_code)), 0) into v_max
      from public.analysis_events e where e.run_id = p_run;
    if v_rank <= v_max then
      return 0;
    end if;
  end if;
  select coalesce(max(e.seq), 0) + 1 into v_seq from public.analysis_events e where e.run_id = p_run;
  insert into public.analysis_events (run_id, case_id, owner_user_id, seq, stage_code)
  values (v_run.id, v_run.case_id, v_run.owner_user_id, v_seq, p_stage_code)
  on conflict do nothing;
  return v_seq;
end $$;
revoke all on function public.analysis_event_append(uuid, text) from public, anon, authenticated, service_role;
grant execute on function public.analysis_event_append(uuid, text) to app_system;

-- ── 6. follow-up allowance: one counter per analysis ──────────────────────────────────────────────
alter table public.case_chat_messages add column if not exists run_id uuid;

create table public.case_chat_allowance (
  case_id       uuid not null,
  -- The analysis (workflow run) the questions belong to; the nil uuid for a case whose analysis is not known.
  run_id        uuid not null,
  owner_user_id uuid not null,
  used          integer not null default 0 check (used >= 0),
  created_at    timestamptz not null default now(),
  primary key (case_id, run_id),
  constraint case_chat_allowance_case_owner_fk foreign key (case_id, owner_user_id)
    references public.cases (id, owner_user_id) on delete cascade
);
alter table public.case_chat_allowance enable row level security;
alter table public.case_chat_allowance force row level security;
revoke all on public.case_chat_allowance from public, anon, authenticated, service_role;
grant select on public.case_chat_allowance to authenticated;
create policy case_chat_allowance_select_own on public.case_chat_allowance for select to authenticated
  using (owner_user_id = (select auth.uid()));

-- Takes one question from the analysis's allowance of `p_limit`, atomically. Returns the number used after taking it, or
-- -1 when the allowance is already used up (nothing is taken). Runs as the caller's own account (auth.uid()): the
-- case must be theirs. The counter lives only here, so a client cannot lower it, and it is never reset: a new analysis
-- is a new row, an old analysis keeps its own count.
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

-- Backfill: what each case has already used becomes the count of its newest finished analysis (or the nil analysis).
insert into public.case_chat_allowance (case_id, run_id, owner_user_id, used)
select m.case_id,
       coalesce((select r.id from public.workflow_runs r
                  where r.case_id = m.case_id and r.owner_user_id = m.owner_user_id and r.definition = 'case_analysis'
                    and r.status in ('complete', 'partial')
                  order by r.finished_at desc nulls last, r.created_at desc limit 1),
                '00000000-0000-0000-0000-000000000000'::uuid),
       m.owner_user_id,
       count(*)::integer
  from public.case_chat_messages m
 where m.counted
 group by m.case_id, m.owner_user_id
on conflict do nothing;

-- Withdrawing consent also stamps the account's consent records, so GET /consent/status asks again. The body is the
-- 20261128000001 one plus the consent_records statement.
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
  -- the number and its consent are erased, not just ignored; this is the same state as STOP in the app
  update public.reminder_preferences
     set channel = 'none', phone = null, consent_at = null, consent_version = null, opted_out_at = now(), updated_at = now()
   where patient_user_id = v_owner and (channel <> 'none' or phone is not null or opted_out_at is null);
  get diagnostics v_reminders = row_count;
  update public.profiles set consented_at = null, consent_version = null where user_id = v_owner;
  update public.consent_records set withdrawn_at = now() where account_id = v_owner and withdrawn_at is null;
  return jsonb_build_object('share_links_revoked', v_links, 'notice_devices_removed', v_devices,
                            'reminders_stopped', v_reminders, 'app_consent_cleared', true);
end $$;

-- The data export (20261128000001) plus the three tables above: the consent history, the progress events and the follow-up
-- counters. Same security-definer pattern; every block selects by the caller's own id only.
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
