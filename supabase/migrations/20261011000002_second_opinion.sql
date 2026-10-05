-- Phase 5: the second-opinion lifecycle.
--
-- * documents.role marks a document as part of the person's own records ('record', the default and every existing
--   row) or as the second doctor's document ('second_opinion'). The first analysis reads only records; the
--   second-opinion run reads only second-opinion documents. It is fixed at creation.
-- * workflow_runs.baseline_run_id links a second-opinion run to the finished analysis it is compared with (same
--   case, same owner). The system path may read that baseline's artifacts ONLY while the second-opinion run is
--   active, so a finished run is never readable by the system again without a live run that names it.

alter table public.documents
  add column role text not null default 'record' check (role in ('record', 'second_opinion'));
create index documents_case_role_idx on public.documents (case_id, role);
-- "One ready document per content hash per case" now holds per role: the same file may be a record and the second
-- doctor's document (the person gave both doctors the same report) without one being called a duplicate.
drop index public.documents_one_ready_per_hash;
create unique index documents_one_ready_per_hash
  on public.documents (case_id, role, sha256)
  where status = 'ready' and sha256 is not null;
create trigger documents_role_immutable before update on public.documents
  for each row execute function app_private.enforce_immutable_column('role');
grant select (role) on public.documents to app_system;

alter table public.workflow_runs
  add column baseline_run_id uuid,
  add constraint workflow_runs_baseline_not_self check (baseline_run_id is null or baseline_run_id <> id),
  add constraint workflow_runs_baseline_same_case_owner foreign key (baseline_run_id, case_id, owner_user_id)
    references public.workflow_runs (id, case_id, owner_user_id) on delete cascade;
create index workflow_runs_baseline_idx on public.workflow_runs (baseline_run_id) where baseline_run_id is not null;

create policy analysis_artifacts_system_baseline_select on public.analysis_artifacts for select to app_system
  using (exists (select 1 from public.workflow_runs s
                  where s.baseline_run_id = analysis_artifacts.run_id
                    and s.orchestrator = 'n8n' and s.status in ('queued', 'running')));

do $$
declare
  bad text;
begin
  select string_agg(distinct table_name || '.' || column_name, ', ') into bad
  from information_schema.role_column_grants
  where table_schema = 'public' and grantee = 'app_system' and privilege_type = 'SELECT'
    and table_name = 'documents'
    and column_name not in ('id', 'owner_user_id', 'case_id', 'type', 'status', 'storage_path', 'mime_type',
                            'size_bytes', 'sha256', 'pages', 'ocr_confidence', 'role');
  if bad is not null then
    raise exception 'app_system can read unexpected document columns: %', bad;
  end if;
  if exists (select from information_schema.role_table_grants
              where table_schema = 'public' and table_name = 'analysis_artifacts'
                and grantee in ('anon', 'service_role', 'authenticated') and privilege_type <> 'SELECT') then
    raise exception 'clients may only SELECT analysis_artifacts';
  end if;
end $$;
