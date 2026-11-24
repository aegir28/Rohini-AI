-- Confirmed Case File v0: a doctor who opens a shared case can mark each key fact in the brief as Confirmed,
-- Corrected (with a short typed correction) or Not sure, and can say "Looks right overall". The patient then sees
-- a plain line on their own case. NOT APPLIED to any database by this change; the feature is also behind the
-- backend flag ADVISORAI_CONFIRMED_CASE_FILE_ENABLED, which is off by default.
-- ADDITIVE: two new tables and six functions; nothing existing is edited. Rollback:
-- supabase/rollback/20261126000001_confirmed_case_file.down.sql.
--
--   * case_share_fact_checks: one row per (share link, fact). A fact is a line the BACKEND derives from the frozen
--     case report (medicine as written, condition as written in the records, allergy, key result, date); the row
--     keeps the fact's key and the label that was shown, so a later change to the report cannot rewrite what the
--     doctor looked at. A doctor's identity is NOT stored: the share link is anonymous by design, so a row carries
--     only the link id (never the raw token). NO direct grants: every read and write is a SECURITY DEFINER function.
--   * case_share_fact_reviews: at most one row per link, set when the doctor taps "Looks right overall".
--   * Writes are accepted only while the link is valid (not revoked, not expired), the same rule as a rating.
--     A view cap is not applied (confirming is not another view): case_share_peek reads the report WITHOUT
--     counting a view.
--   * Audit: the backend writes one content-free audit_logs row per doctor write through its audit writer
--     (action, link id, state; never the fact text or the correction), as it does for billing.
--   * The owner (patient) reads the latest review of their own case through case_fact_review_for_case().
--   * admin_list_fact_corrections: the internal list of reading mistakes (corrected facts: label + correction
--     only, no owner id, no case id, no link id) for regression drafts. app_system only; the API layer gates admins.
--   * Retention: rows go with their link (on delete cascade), so with the case, the run and the account. Revoking
--     a link keeps its checks (the patient keeps seeing the review), like a rating.

create table public.case_share_fact_checks (
  id            uuid primary key default gen_random_uuid(),
  link_id       uuid not null references public.case_share_links (id) on delete cascade,
  owner_user_id uuid not null,
  case_id       uuid not null,
  fact_key      text not null check (fact_key ~ '^[a-z]{3,12}_[0-9a-f]{10}$'),
  fact_kind     text not null check (fact_kind in ('medicine', 'condition', 'allergy', 'result', 'date')),
  -- What the doctor was shown for this fact (the report's own words), kept so it cannot change afterwards.
  label         text not null check (char_length(label) between 1 and 300),
  state         text not null check (state in ('confirmed', 'corrected', 'not_sure')),
  -- The doctor's typed correction: required for 'corrected', absent otherwise. Never merged into the AI text.
  correction    text check (correction is null or char_length(correction) between 1 and 200),
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now(),
  constraint case_share_fact_checks_unique unique (link_id, fact_key),
  constraint case_share_fact_checks_correction_rule check ((state = 'corrected') = (correction is not null))
);
create index case_share_fact_checks_owner_idx on public.case_share_fact_checks (owner_user_id, case_id, updated_at desc);
alter table public.case_share_fact_checks enable row level security;
alter table public.case_share_fact_checks force row level security;
revoke all on public.case_share_fact_checks from public, anon, authenticated, service_role;

create table public.case_share_fact_reviews (
  link_id       uuid primary key references public.case_share_links (id) on delete cascade,
  owner_user_id uuid not null,
  case_id       uuid not null,
  overall_at    timestamptz not null default now()
);
alter table public.case_share_fact_reviews enable row level security;
alter table public.case_share_fact_reviews force row level security;
revoke all on public.case_share_fact_reviews from public, anon, authenticated, service_role;

-- Same answer as case_share_resolve, but WITHOUT counting a view: the doctor's taps must not use up a view cap.
-- Zero rows for every failure (no oracle), exactly like case_share_resolve.
create or replace function public.case_share_peek(p_token text)
returns table (link_id uuid, owner_user_id uuid, case_id uuid, run_id uuid, case_report jsonb)
language sql stable security definer set search_path = '' as $$
  select l.id, l.owner_user_id, l.case_id, l.run_id, a.payload
    from public.case_share_links l
    join public.analysis_artifacts a on a.run_id = l.run_id and a.kind = 'case_report'
   where l.token_hash = encode(sha256(convert_to(p_token, 'utf8')), 'hex')
     and l.revoked_at is null
     and l.expires_at > now()
   limit 1
$$;
revoke all on function public.case_share_peek(text) from public, anon, authenticated, service_role;
grant execute on function public.case_share_peek(text) to app_system;

-- One fact, one state. Upsert: the latest tap replaces the earlier one. False when the link is not valid.
create or replace function public.case_share_fact_set(
  p_token text, p_fact_key text, p_kind text, p_label text, p_state text, p_correction text default null
) returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  v_link record;
  v_correction text := nullif(btrim(coalesce(p_correction, '')), '');
begin
  if p_state not in ('confirmed', 'corrected', 'not_sure') then
    raise exception 'invalid_state' using errcode = 'CS003';
  end if;
  if (p_state = 'corrected') <> (v_correction is not null) then
    raise exception 'invalid_correction' using errcode = 'CS004';
  end if;
  select l.id, l.owner_user_id, l.case_id into v_link
    from public.case_share_links l
   where l.token_hash = encode(sha256(convert_to(p_token, 'utf8')), 'hex')
     and l.revoked_at is null and l.expires_at > now();
  if not found then
    return false;
  end if;
  insert into public.case_share_fact_checks (link_id, owner_user_id, case_id, fact_key, fact_kind, label, state, correction)
    values (v_link.id, v_link.owner_user_id, v_link.case_id, p_fact_key, p_kind, p_label, p_state, v_correction)
  on conflict (link_id, fact_key) do update
    set state = excluded.state, correction = excluded.correction, updated_at = now();
  return true;
end $$;
revoke all on function public.case_share_fact_set(text, text, text, text, text, text) from public, anon, authenticated, service_role;
grant execute on function public.case_share_fact_set(text, text, text, text, text, text) to app_system;

-- "Looks right overall": every fact the doctor has not answered yet is marked confirmed. p_facts is the list the
-- BACKEND derived from the report: [{"key":..., "kind":..., "label":...}]. Answers already given are kept.
-- Returns how many were added, or -1 when the link is not valid.
create or replace function public.case_share_fact_overall(p_token text, p_facts jsonb) returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_link record;
  v_added integer := 0;
begin
  if jsonb_typeof(p_facts) is distinct from 'array' or jsonb_array_length(p_facts) > 60 then
    raise exception 'invalid_facts' using errcode = 'CS005';
  end if;
  select l.id, l.owner_user_id, l.case_id into v_link
    from public.case_share_links l
   where l.token_hash = encode(sha256(convert_to(p_token, 'utf8')), 'hex')
     and l.revoked_at is null and l.expires_at > now();
  if not found then
    return -1;
  end if;
  with ins as (
    insert into public.case_share_fact_checks (link_id, owner_user_id, case_id, fact_key, fact_kind, label, state)
      select v_link.id, v_link.owner_user_id, v_link.case_id, f ->> 'key', f ->> 'kind', f ->> 'label', 'confirmed'
        from jsonb_array_elements(p_facts) f
    on conflict (link_id, fact_key) do nothing
    returning 1
  )
  select count(*) into v_added from ins;
  insert into public.case_share_fact_reviews (link_id, owner_user_id, case_id)
    values (v_link.id, v_link.owner_user_id, v_link.case_id)
  on conflict (link_id) do update set overall_at = now();
  return v_added;
end $$;
revoke all on function public.case_share_fact_overall(text, jsonb) from public, anon, authenticated, service_role;
grant execute on function public.case_share_fact_overall(text, jsonb) to app_system;

-- What the doctor has answered so far on this link, so the page can show the taps again after a reload.
create or replace function public.case_share_fact_list(p_token text)
returns table (fact_key text, state text, correction text, overall_at timestamptz)
language sql stable security definer set search_path = '' as $$
  select c.fact_key, c.state, c.correction, r.overall_at
    from public.case_share_links l
    join public.case_share_fact_checks c on c.link_id = l.id
    left join public.case_share_fact_reviews r on r.link_id = l.id
   where l.token_hash = encode(sha256(convert_to(p_token, 'utf8')), 'hex')
     and l.revoked_at is null and l.expires_at > now()
   order by c.created_at
$$;
revoke all on function public.case_share_fact_list(text) from public, anon, authenticated, service_role;
grant execute on function public.case_share_fact_list(text) to app_system;

-- The patient reads the latest doctor review of THEIR OWN case (the link whose checks were updated last).
create or replace function public.case_fact_review_for_case(p_case_id uuid)
returns table (fact_key text, fact_kind text, label text, state text, correction text, updated_at timestamptz)
language sql stable security definer set search_path = '' as $$
  select c.fact_key, c.fact_kind, c.label, c.state, c.correction, c.updated_at
    from public.case_share_fact_checks c
   where c.owner_user_id = auth.uid()
     and c.case_id = p_case_id
     and c.link_id = (
       select c2.link_id from public.case_share_fact_checks c2
        where c2.owner_user_id = auth.uid() and c2.case_id = p_case_id
        order by c2.updated_at desc limit 1)
   order by c.created_at
$$;
revoke all on function public.case_fact_review_for_case(uuid) from public, anon, authenticated, service_role;
grant execute on function public.case_fact_review_for_case(uuid) to authenticated;

-- The internal list of reading mistakes: what the report showed and what a doctor typed instead. Nothing that
-- identifies a person, a case, a link or a run.
create or replace function public.admin_list_fact_corrections(p_limit integer default 50) returns jsonb
language sql stable security definer set search_path = '' as $$
  select coalesce(jsonb_agg(to_jsonb(r)), '[]'::jsonb)
    from (select c.fact_kind, c.label, c.correction, c.updated_at
            from public.case_share_fact_checks c
           where c.state = 'corrected'
           order by c.updated_at desc
           limit least(greatest(p_limit, 1), 200)) r
$$;
revoke all on function public.admin_list_fact_corrections(integer) from public, anon, authenticated, service_role;
grant execute on function public.admin_list_fact_corrections(integer) to app_system;
