-- Re-analysis, report versions and the administrator's error tools (additive).
--   * workflow_runs.reanalysis_mode ('quick' reuses the cached reading of documents and images, 'full' reads everything
--     again) and workflow_runs.user_note (what the person added when asking for a new review). Both are NULL for a
--     first analysis. The owner reads them under the existing row policy; the pipeline role can insert them.
--   * error_reports: what an administrator reports about a bad output (a mistake type and a short note). No policy and
--     no table privilege for any API role: only the three SECURITY DEFINER functions below touch it, and only
--     app_system may execute them (the backend then allows named administrators only).
--   * admin_error_stats: counts of every kind of mistake the final quality checker corrected (from the stored
--     quality_log artifacts) and of the reports, per day. Counters only: never text, never a person's data.
-- Rollback: supabase/rollback/20261020000001_reanalysis_and_error_reports.down.sql

alter table public.workflow_runs
  add column reanalysis_mode text check (reanalysis_mode in ('quick', 'full')),
  add column user_note text check (user_note is null or char_length(user_note) <= 1000);

create table public.error_reports (
  id               uuid primary key default gen_random_uuid(),
  created_at       timestamptz not null default now(),
  reporter_user_id uuid not null,
  case_id          uuid,
  run_id           uuid,
  section          text check (section is null or section ~ '^[a-z_]{1,40}$'),
  mistake          text not null check (mistake ~ '^[a-z][a-z0-9_]{0,59}$'),
  note             text check (note is null or char_length(note) <= 2000),
  status           text not null default 'new' check (status in ('new', 'regression_drafted', 'closed')),
  draft_case       text check (draft_case is null or draft_case ~ '^[A-Za-z0-9_.-]{1,80}$')
);
create index error_reports_created_idx on public.error_reports (created_at desc);
alter table public.error_reports enable row level security;
alter table public.error_reports force row level security;
revoke all on public.error_reports from public, anon, authenticated, service_role;

create function public.admin_add_error_report(
  p_reporter uuid, p_case uuid, p_run uuid, p_section text, p_mistake text, p_note text
) returns uuid language plpgsql security definer set search_path = '' as $$
declare v_id uuid;
begin
  insert into public.error_reports (reporter_user_id, case_id, run_id, section, mistake, note)
  values (p_reporter, p_case, p_run, p_section, p_mistake, p_note) returning id into v_id;
  return v_id;
end $$;

create function public.admin_list_error_reports(p_limit int default 50) returns jsonb
language sql stable security definer set search_path = '' as $$
select coalesce(jsonb_agg(to_jsonb(r) order by r.created_at desc), '[]'::jsonb)
from (select id, created_at, case_id, run_id, section, mistake, note, status, draft_case
        from public.error_reports order by created_at desc limit least(greatest(p_limit, 1), 200)) r;
$$;

create function public.admin_mark_error_report(p_id uuid, p_status text, p_draft text) returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  update public.error_reports set status = p_status, draft_case = coalesce(p_draft, draft_case) where id = p_id;
  return found;
end $$;

create function public.admin_error_stats(p_days int default 30) returns jsonb
language sql stable security definer set search_path = '' as $$
with days as (select (now() - make_interval(days => least(greatest(p_days, 1), 366)))::timestamptz as since),
fixes as (
  select date_trunc('day', a.created_at)::date as day, f->>'code' as code, count(*) as n
  from public.analysis_artifacts a, days d,
       lateral jsonb_array_elements(case when jsonb_typeof(a.payload->'fixes') = 'array' then a.payload->'fixes' else '[]'::jsonb end) f
  where a.kind = 'quality_log' and a.created_at >= d.since and (f->>'code') ~ '^[a-z][a-z0-9_]{0,59}$'
  group by 1, 2),
reports as (
  select date_trunc('day', r.created_at)::date as day, r.mistake as code, count(*) as n
  from public.error_reports r, days d where r.created_at >= d.since group by 1, 2)
select jsonb_build_object(
  'auto_corrected', coalesce((select jsonb_agg(jsonb_build_object('day', day, 'code', code, 'count', n) order by day, code) from fixes), '[]'::jsonb),
  'reported', coalesce((select jsonb_agg(jsonb_build_object('day', day, 'code', code, 'count', n) order by day, code) from reports), '[]'::jsonb));
$$;

revoke all on function public.admin_add_error_report(uuid, uuid, uuid, text, text, text) from public, anon, authenticated, service_role;
revoke all on function public.admin_list_error_reports(int) from public, anon, authenticated, service_role;
revoke all on function public.admin_mark_error_report(uuid, text, text) from public, anon, authenticated, service_role;
revoke all on function public.admin_error_stats(int) from public, anon, authenticated, service_role;
grant execute on function public.admin_add_error_report(uuid, uuid, uuid, text, text, text) to app_system;
grant execute on function public.admin_list_error_reports(int) to app_system;
grant execute on function public.admin_mark_error_report(uuid, text, text) to app_system;
grant execute on function public.admin_error_stats(int) to app_system;
