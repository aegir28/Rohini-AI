-- Phase 5: what the person does with the questions an analysis proposed (status and a private note).
--
-- The questions themselves are AI output and live in analysis_artifacts, which is append-only and written only by
-- the system path while a run is active. A person's edits therefore need their own table: one row per (run,
-- question), owner-only under forced RLS. The AI artifacts stay immutable; the API merges the two when it reads.
--
-- The note is the person's own text. It is stored under RLS and is never sent to a model except through the AI
-- gateway's de-identification boundary (ADR 0011).

create table public.question_states (
  id             uuid primary key default gen_random_uuid(),
  owner_user_id  uuid not null default auth.uid(),
  case_id        uuid not null,
  run_id         uuid not null,
  -- The question id from the run's `questions` artifact. A pattern, not a foreign key: the artifact is JSON.
  question_id    text not null check (question_id ~ '^[A-Za-z0-9_.:-]{1,128}$'),
  status         text not null default 'not_asked' check (status in ('not_asked', 'partially_answered', 'answered')),
  note           text check (note is null or char_length(note) <= 2000),
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now(),
  constraint question_states_run_question_key unique (run_id, question_id),
  constraint question_states_run_same_case_owner foreign key (run_id, case_id, owner_user_id)
    references public.workflow_runs (id, case_id, owner_user_id) on delete cascade
);
create index question_states_owner_idx on public.question_states (owner_user_id);
create index question_states_case_idx on public.question_states (case_id);

create trigger question_states_set_updated_at before update on public.question_states
  for each row execute function app_private.set_updated_at();
create trigger question_states_owner_immutable before update on public.question_states
  for each row execute function app_private.enforce_immutable_column('owner_user_id');
create trigger question_states_run_immutable before update on public.question_states
  for each row execute function app_private.enforce_immutable_column('run_id');
create trigger question_states_question_immutable before update on public.question_states
  for each row execute function app_private.enforce_immutable_column('question_id');

alter table public.question_states enable row level security;
alter table public.question_states force row level security;
revoke all on public.question_states from public, anon, authenticated, service_role;

-- A person may read, add and edit (status and note only) their own rows; nobody deletes them directly (they go
-- with the run, which goes with the case).
grant select, insert on public.question_states to authenticated;
grant update (status, note) on public.question_states to authenticated;
create policy question_states_select_own on public.question_states for select to authenticated
  using (owner_user_id = (select auth.uid()));
create policy question_states_insert_own on public.question_states for insert to authenticated
  with check (owner_user_id = (select auth.uid()));
create policy question_states_update_own on public.question_states for update to authenticated
  using (owner_user_id = (select auth.uid()))
  with check (owner_user_id = (select auth.uid()));

-- The system path (n8n side) has no business with a person's question notes.
do $$
begin
  if exists (select from information_schema.role_table_grants
              where table_schema = 'public' and table_name = 'question_states'
                and grantee in ('anon', 'service_role', 'app_system', 'app_backend')) then
    raise exception 'question_states must be reachable only by authenticated users';
  end if;
  if not (select relrowsecurity and relforcerowsecurity from pg_class where oid = 'public.question_states'::regclass) then
    raise exception 'question_states must have RLS enabled and forced';
  end if;
end $$;
