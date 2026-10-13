-- Report downloads: an audit log of who downloaded which report and when (additive).
--   * report_downloads: one row per download (the user's own view, or the administrator's full analysis): the person, the
--     case, the run, the version number (v1, v2 ...), the kind and the time. Counters and ids only: never report text.
--     No policy and no table privilege for any API role; only the SECURITY DEFINER functions below touch it, and only
--     app_system may execute them. The rows have no foreign key on purpose: the log must outlive a deleted case.
--   * record_report_download: a person may log a download of their OWN case; an administrator's "full" download may be of
--     any case (the backend allows named administrators only for that kind).
--   * admin_run_artifacts: the stored results of one run for the administrator's "Download full analysis" (specialist
--     findings, consistency checks, the final checker's log). A fixed list of artifact kinds, read-only.
-- Rollback: supabase/rollback/20261021000001_report_downloads.down.sql

create table public.report_downloads (
  id         uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  user_id    uuid not null,
  case_id    uuid not null,
  run_id     uuid,
  version    integer check (version is null or version between 1 and 9999),
  kind       text not null check (kind in ('user', 'full'))
);
create index report_downloads_case_idx on public.report_downloads (case_id, created_at desc);
create index report_downloads_user_idx on public.report_downloads (user_id, created_at desc);
alter table public.report_downloads enable row level security;
alter table public.report_downloads force row level security;
revoke all on public.report_downloads from public, anon, authenticated, service_role;

create function public.record_report_download(p_user uuid, p_case uuid, p_run uuid, p_version int, p_kind text)
returns uuid language plpgsql security definer set search_path = '' as $$
declare v_id uuid;
begin
  if p_kind = 'user' and not exists (select 1 from public.cases c where c.id = p_case and c.owner_user_id = p_user) then
    raise exception 'case_not_found' using errcode = 'P0002';
  end if;
  insert into public.report_downloads (user_id, case_id, run_id, version, kind)
  values (p_user, p_case, p_run, p_version, p_kind) returning id into v_id;
  return v_id;
end $$;

create function public.admin_list_report_downloads(p_limit int default 50) returns jsonb
language sql stable security definer set search_path = '' as $$
select coalesce(jsonb_agg(to_jsonb(r) order by r.created_at desc), '[]'::jsonb)
from (select id, created_at, user_id, case_id, run_id, version, kind
        from public.report_downloads order by created_at desc limit least(greatest(p_limit, 1), 200)) r;
$$;

create function public.admin_run_artifacts(p_run uuid) returns jsonb
language sql stable security definer set search_path = '' as $$
select coalesce(jsonb_agg(jsonb_build_object('kind', a.kind, 'key', a.key, 'status', a.status, 'payload', a.payload)
                          order by a.kind, a.key), '[]'::jsonb)
from public.analysis_artifacts a
where a.run_id = p_run
  and a.kind in ('case_report', 'quality_log', 'what_changed', 'interim_assessment', 'interim_comparison', 'specialist',
                 'synthesis', 'facts', 'document_issues');
$$;

revoke all on function public.record_report_download(uuid, uuid, uuid, int, text) from public, anon, authenticated, service_role;
revoke all on function public.admin_list_report_downloads(int) from public, anon, authenticated, service_role;
revoke all on function public.admin_run_artifacts(uuid) from public, anon, authenticated, service_role;
grant execute on function public.record_report_download(uuid, uuid, uuid, int, text) to app_system;
grant execute on function public.admin_list_report_downloads(int) to app_system;
grant execute on function public.admin_run_artifacts(uuid) to app_system;
