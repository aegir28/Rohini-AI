-- Data rights (gate data_rights_workflows): export, withdraw consent, privacy/grievance tickets, complete erasure.
-- ADDITIVE: one new table, seven new functions, one replaced function. NOT applied to any live database: it waits for the
-- founder's review. Design note: company/engineering/gate-data-rights.md. Rollback: supabase/rollback/20261127000006_data_rights.down.sql.
--   * support_tickets: what a person writes to us (a privacy concern, a wrong report, a correction request) with a status
--     they can see. No table grant at all: every read and write is a SECURITY DEFINER function with an empty search_path.
--     The patient's functions run as the patient (auth.uid()); the administrator's list and status change are app_system
--     only (the API layer then allows named administrators only). Rows go with the account (on delete cascade); a case
--     that is deleted leaves the ticket in place with case_id cleared.
--   * export_my_data(): ONE jsonb document with everything the app holds for auth.uid(): every block selects by the
--     caller's own id, so another person's data cannot appear. Secrets are left out (share-link hashes, push tokens).
--   * consent_withdraw_all(): revokes every share link, removes this person's phones from push, stops text reminders and
--     erases the stored number, and clears the app consent so the consent screen is shown again. Cases are NOT deleted
--     (deleting a case is the separate way to stop AI processing of it).
--   * my_data_counts(): how many rows of each kind the person has (counts only), used for the deletion receipt.
--   * account_erase_prepare(): the existing function, now also erasing the tables that hold a user id with no cascade from
--     auth.users (report_downloads, error_reports, sample_ratings). Paid-order anonymisation is unchanged.
-- Retained after deletion (stated in the receipt): anonymised paid orders, earlier audit rows (ids and codes only),
-- backups until they age out, and registry_reviews rows of an administrator (a professional review record).

create table public.support_tickets (
  id            uuid primary key default gen_random_uuid(),
  owner_user_id uuid not null references auth.users (id) on delete cascade,
  kind          text not null check (kind in ('privacy_concern', 'report_error', 'correction', 'other')),
  case_id       uuid references public.cases (id) on delete set null,
  message       text not null check (char_length(message) between 3 and 2000),
  status        text not null default 'open' check (status in ('open', 'in_review', 'resolved', 'closed')),
  -- A short answer from our side, shown to the owner next to the status. Never required.
  resolution    text check (resolution is null or char_length(resolution) <= 500),
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now()
);
create index support_tickets_owner_idx on public.support_tickets (owner_user_id, created_at desc);
create index support_tickets_status_idx on public.support_tickets (status, created_at desc);
alter table public.support_tickets enable row level security;
alter table public.support_tickets force row level security;
revoke all on public.support_tickets from public, anon, authenticated, service_role;

-- A person may file 5 tickets in 24 hours and have 20 open at once; more is refused with PT003 (the API makes it a calm 429).
create or replace function public.support_ticket_create(p_kind text, p_case uuid, p_message text)
returns uuid language plpgsql security definer set search_path = '' as $$
declare
  v_owner uuid := auth.uid();
  v_id uuid;
begin
  if v_owner is null then
    raise exception 'not signed in' using errcode = '28000';
  end if;
  if p_kind not in ('privacy_concern', 'report_error', 'correction', 'other') then
    raise exception 'unknown kind' using errcode = '22023';
  end if;
  if p_message is null or char_length(btrim(p_message)) < 3 or char_length(p_message) > 2000 then
    raise exception 'message length' using errcode = '22023';
  end if;
  if p_case is not null and not exists (select 1 from public.cases c where c.id = p_case and c.owner_user_id = v_owner) then
    raise exception 'case not found' using errcode = 'PT004';
  end if;
  if (select count(*) from public.support_tickets t where t.owner_user_id = v_owner and t.created_at > now() - interval '24 hours') >= 5
     or (select count(*) from public.support_tickets t where t.owner_user_id = v_owner and t.status in ('open', 'in_review')) >= 20 then
    raise exception 'too many tickets' using errcode = 'PT003';
  end if;
  insert into public.support_tickets (owner_user_id, kind, case_id, message)
    values (v_owner, p_kind, p_case, btrim(p_message)) returning id into v_id;
  return v_id;
end $$;

create or replace function public.support_ticket_list_mine()
returns table (id uuid, kind text, case_id uuid, message text, status text, resolution text, created_at timestamptz, updated_at timestamptz)
language sql stable security definer set search_path = '' as $$
  select t.id, t.kind, t.case_id, t.message, t.status, t.resolution, t.created_at, t.updated_at
    from public.support_tickets t where t.owner_user_id = auth.uid()
   order by t.created_at desc limit 100
$$;

-- The administrator's console. owner_user_id is included on purpose: a privacy concern has to be answerable. The message is
-- what the person wrote; the form tells them not to include health details.
create or replace function public.admin_support_ticket_list(p_limit integer default 100)
returns jsonb language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(to_jsonb(r) order by r.created_at desc), '[]'::jsonb)
    from (select id, owner_user_id, kind, case_id, message, status, resolution, created_at, updated_at
            from public.support_tickets order by created_at desc limit least(greatest(p_limit, 1), 200)) r
$$;

create or replace function public.admin_support_ticket_set(p_id uuid, p_status text, p_resolution text)
returns boolean language plpgsql security definer set search_path = '' as $$
begin
  if p_status not in ('open', 'in_review', 'resolved', 'closed') then
    raise exception 'unknown status' using errcode = '22023';
  end if;
  update public.support_tickets
     set status = p_status, resolution = coalesce(left(p_resolution, 500), resolution), updated_at = now()
   where id = p_id;
  return found;
end $$;

-- Everything the app holds for the caller. Each block selects by the caller's own id; no block joins another person's rows.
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

-- Counts only: how much of each kind the caller has. Used for the deletion receipt.
create or replace function public.my_data_counts() returns jsonb
language plpgsql stable security definer set search_path = '' as $$
declare
  v_owner uuid := auth.uid();
begin
  if v_owner is null then
    raise exception 'not signed in' using errcode = '28000';
  end if;
  return jsonb_build_object(
    'people', (select count(*) from public.people where owner_user_id = v_owner),
    'cases', (select count(*) from public.cases where owner_user_id = v_owner),
    'documents', (select count(*) from public.documents where owner_user_id = v_owner),
    'reports', (select count(*) from public.workflow_runs where owner_user_id = v_owner),
    'chat_messages', (select count(*) from public.case_chat_messages where owner_user_id = v_owner),
    'share_links', (select count(*) from public.case_share_links where owner_user_id = v_owner),
    'appointments', (select count(*) from public.appointment_requests where patient_user_id = v_owner),
    'notice_devices', (select count(*) from public.push_devices where owner_user_id = v_owner),
    'tickets', (select count(*) from public.support_tickets where owner_user_id = v_owner),
    'credit_orders', (select count(*) from public.credit_orders where owner_user_id = v_owner)
  );
end $$;

-- Withdraw every consent the app can act on. Returns counts only.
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
  return jsonb_build_object('share_links_revoked', v_links, 'notice_devices_removed', v_devices,
                            'reminders_stopped', v_reminders, 'app_consent_cleared', true);
end $$;

-- Replaces the 20261102000001 body: the same paid-order anonymisation, plus erasure of the rows that name the person but have
-- no cascade from auth.users. Safe to call again.
create or replace function public.account_erase_prepare(p_owner uuid) returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_count integer;
begin
  perform pg_advisory_xact_lock(hashtextextended('account_erase:' || p_owner::text, 0));
  insert into public.account_erasure_orders (provider, provider_order_id, quantity, amount_paise, currency, payment_id, paid_at)
    select o.provider, o.provider_order_id, o.quantity, o.amount_paise, o.currency, o.payment_id, o.paid_at
    from public.credit_orders o
    where o.owner_user_id = p_owner and o.status = 'paid'
    on conflict (provider, provider_order_id) do nothing;
  select count(*)::integer into v_count from public.credit_orders where owner_user_id = p_owner and status = 'paid';
  delete from public.report_downloads where user_id = p_owner;
  delete from public.error_reports where reporter_user_id = p_owner;
  delete from public.sample_ratings where rater_user_id = p_owner;
  return v_count;
end $$;

revoke all on function
  public.support_ticket_create(text, uuid, text), public.support_ticket_list_mine(), public.export_my_data(),
  public.my_data_counts(), public.consent_withdraw_all(),
  public.admin_support_ticket_list(integer), public.admin_support_ticket_set(uuid, text, text)
  from public, anon, authenticated, service_role;
grant execute on function
  public.support_ticket_create(text, uuid, text), public.support_ticket_list_mine(), public.export_my_data(),
  public.my_data_counts(), public.consent_withdraw_all() to authenticated;
grant execute on function public.admin_support_ticket_list(integer), public.admin_support_ticket_set(uuid, text, text) to app_system;
revoke all on function public.account_erase_prepare(uuid) from public, anon, authenticated, service_role;
grant execute on function public.account_erase_prepare(uuid) to app_system;
