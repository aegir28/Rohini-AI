-- eval_runs: additive score table, reachable by no client role and no app role; no identity keys; sane shapes.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

select has_table('public', 'eval_runs', 'eval_runs exists');
select is((select relrowsecurity and relforcerowsecurity from pg_class where oid = 'public.eval_runs'::regclass), true,
  'row level security is enabled and forced');
select is((select count(*)::int from information_schema.role_table_grants
            where table_schema = 'public' and table_name = 'eval_runs'
              and grantee in ('anon', 'authenticated', 'service_role', 'app_system', 'app_backend', 'public')), 0,
  'no client or app role holds any privilege on it');
select is((select count(*)::int from pg_policies where schemaname = 'public' and tablename = 'eval_runs' and roles <> '{postgres}'), 0,
  'no policy exists for any role but the owner');

select lives_ok($$insert into public.eval_runs (git_sha, branch, cases, passed, scores)
  values ('abcdef1', 'upgrade/v2', 21, true, '{"uncited_claims": 0, "planted_caught": 1.0}')$$, 'a score row can be written by the owner');
select throws_ok($$insert into public.eval_runs (git_sha, branch, cases, passed, scores)
  values ('not-a-sha', 'x', 1, true, '{}')$$, '23514', null, 'a bad revision is refused');
select throws_ok($$insert into public.eval_runs (git_sha, branch, cases, passed, scores)
  values ('abcdef1', 'x', 1, true, '{"email": "a@b.c"}')$$, '23514', null, 'identity keys are refused in scores');

select * from finish();
rollback;
