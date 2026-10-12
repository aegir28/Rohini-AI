-- Evaluation scores per run (additive; no existing table or row is touched).
--
-- The offline evaluation harness (evals/) scores the pipeline on synthetic cases: planted discrepancies caught, uncited
-- claims, banned phrases, chart-type correctness. A row here is one scored run, so scores can be compared over time.
-- Nothing in it is patient data: it holds counts, ratios and the git revision. It is written by the CI job or an operator
-- with the table owner's credentials and is NOT reachable by the app roles or by any client role (no policy, no grant),
-- exactly like ai_budget_reservations.
--
-- Rollback: supabase/rollback/20261018000001_eval_runs.down.sql (drops only this table).
create table public.eval_runs (
  id          uuid primary key default gen_random_uuid(),
  created_at  timestamptz not null default now(),
  git_sha     text not null check (git_sha ~ '^[0-9a-f]{7,40}$'),
  branch      text not null check (length(branch) between 1 and 200),
  cases       integer not null check (cases >= 0),
  passed      boolean not null,
  scores      jsonb not null check (jsonb_typeof(scores) = 'object' and not app_private.case_json_has_identity(scores))
);
create index eval_runs_created_idx on public.eval_runs (created_at desc);

alter table public.eval_runs enable row level security;
alter table public.eval_runs force row level security;
revoke all on public.eval_runs from public, anon, authenticated, service_role, app_system;
create policy eval_runs_owner_only on public.eval_runs for all to postgres using (true) with check (true);
