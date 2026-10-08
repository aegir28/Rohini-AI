-- Every function in app_private has a pinned search_path (Supabase advisor 0011), and the four that were open still work.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

select is(
  (select count(*)::int from pg_proc p join pg_namespace n on n.oid = p.pronamespace
    where n.nspname = 'app_private'
      and not exists (select 1 from unnest(coalesce(p.proconfig, '{}')) c where c like 'search_path=%')),
  0,
  'no app_private function runs with a caller-controlled search_path'
);

select is(app_private.case_json_has_identity('{"email":"x"}'::jsonb), true, 'identity keys are still detected');
select is(app_private.case_json_has_identity('{"symptom":"x"}'::jsonb), false, 'and ordinary keys are not');

select * from finish();
rollback;
