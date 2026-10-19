-- Prescription evidence review and the per-case demographic snapshot.
--   * patients (one row per case, created with the case) gains age_months / age_group and becomes a FROZEN snapshot:
--     the demographic columns cannot change after the case exists, so editing the saved profile later never alters
--     an existing case (and its reports stay reproducible).
--   * evidence_reviews: the append-only trail of what a person confirmed, corrected or rejected on the evidence
--     shown from their own prescription (marks seen on the page, printed lines). Nothing is ever updated or deleted
--     by a client; the "current" value is the latest event, derived at read time.
-- Additive only. RLS on, owner-only.

alter table public.patients
  add column if not exists age_months smallint,
  add column if not exists age_group text;
alter table public.patients
  add constraint patients_age_months_check check (age_months is null or age_months between 0 and 11),
  add constraint patients_age_group_check check (
    age_group is null or age_group in ('newborn', 'infant', 'child', 'adolescent', 'adult', 'older_adult', 'unknown'));

create or replace function app_private.patients_snapshot_frozen() returns trigger
language plpgsql set search_path = '' as $$
begin
  if new.age_years is distinct from old.age_years
     or new.age_months is distinct from old.age_months
     or new.age_group is distinct from old.age_group
     or new.sex is distinct from old.sex then
    raise exception 'the demographic snapshot of a case is frozen' using errcode = '42501';
  end if;
  return new;
end $$;
revoke all on function app_private.patients_snapshot_frozen() from public;
create trigger patients_snapshot_frozen before update on public.patients
  for each row execute function app_private.patients_snapshot_frozen();

create table public.evidence_reviews (
  id               uuid primary key default gen_random_uuid(),
  owner_user_id    uuid not null default auth.uid(),
  case_id          uuid not null,
  document_id      uuid not null,
  run_id           uuid,
  item_kind        text not null check (item_kind in ('mark', 'line')),
  item_id          text not null check (item_id ~ '^[A-Za-z0-9_.:-]{1,128}$'),
  -- 1, 2, 3 ... per item: the optimistic-concurrency token (a second writer with the same version is refused).
  version          integer not null check (version >= 1),
  action           text not null check (action in ('confirm', 'correct', 'reject')),
  -- Typed values of a correction (contract fields only); empty for confirm / reject.
  corrected        jsonb not null default '{}'::jsonb check (jsonb_typeof(corrected) = 'object' and pg_column_size(corrected) < 4000),
  note             text check (note is null or char_length(note) <= 300),
  contract_version text not null check (contract_version ~ '^[a-z][a-z0-9-]*\.v[0-9]+$'),
  -- The client's idempotency key: the same key never writes a second row.
  request_key      text check (request_key is null or request_key ~ '^[A-Za-z0-9_.:-]{8,128}$'),
  created_at       timestamptz not null default now(),
  constraint evidence_reviews_case_owner_fk foreign key (case_id, owner_user_id)
    references public.cases (id, owner_user_id) on delete cascade,
  constraint evidence_reviews_document_fk foreign key (document_id, case_id, owner_user_id)
    references public.documents (id, case_id, owner_user_id) on delete cascade,
  constraint evidence_reviews_item_version_key unique (owner_user_id, case_id, document_id, item_kind, item_id, version),
  constraint evidence_reviews_request_key_key unique (owner_user_id, request_key),
  constraint evidence_reviews_correct_has_values check (action <> 'correct' or corrected <> '{}'::jsonb)
);
create index evidence_reviews_case_idx on public.evidence_reviews (case_id, document_id, created_at);

create or replace function app_private.evidence_reviews_append_only() returns trigger
language plpgsql set search_path = '' as $$
begin
  raise exception 'evidence_reviews is append-only' using errcode = '42501';
end $$;
revoke all on function app_private.evidence_reviews_append_only() from public;
create trigger evidence_reviews_no_update before update on public.evidence_reviews
  for each row execute function app_private.evidence_reviews_append_only();

alter table public.evidence_reviews enable row level security;
alter table public.evidence_reviews force row level security;
revoke all on public.evidence_reviews from public, anon, authenticated, service_role;
-- Clients read and append their own events; nobody updates or deletes (no privilege, no policy, and a trigger).
grant select, insert on public.evidence_reviews to authenticated;
create policy evidence_reviews_select_own on public.evidence_reviews for select to authenticated
  using (owner_user_id = (select auth.uid()));
create policy evidence_reviews_insert_own on public.evidence_reviews for insert to authenticated
  with check (owner_user_id = (select auth.uid()));

-- The orchestration path reads the case's snapshot with a column-level grant; the two new columns join it.
grant select (age_months, age_group) on public.patients to app_system;

-- A re-analysis reads the person's reviews of their own printed prescription lines on the system path, only while a
-- run of that case is active (the same rule as the other per-run tables); it never writes them.
grant select on public.evidence_reviews to app_system;
create policy evidence_reviews_system_select on public.evidence_reviews for select to app_system
  using (exists (select 1 from public.workflow_runs r
                  where r.case_id = evidence_reviews.case_id and r.owner_user_id = evidence_reviews.owner_user_id
                    and r.status in ('queued', 'running')));
