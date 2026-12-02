-- Doctor share links: only the owner may create/list/revoke their own; resolving and feedback are app_system only;
-- no role can read the raw token or a doctor's rating except the owner, through the functions, never the tables.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

select has_table('public', 'case_share_links', 'the share-links table exists');
select has_table('public', 'case_share_feedback', 'the feedback table exists');

select is(has_table_privilege('authenticated', 'public.case_share_links', 'select'), false, 'no role reads the table directly');
select is(has_table_privilege('app_system', 'public.case_share_links', 'select'), false, 'not even the system role');
select is(has_table_privilege('authenticated', 'public.case_share_feedback', 'select'), false, 'nor the feedback table');
select is(has_table_privilege('anon', 'public.case_share_links', 'select'), false, 'nor anon');

select is(has_function_privilege('authenticated', 'public.case_share_create(uuid, uuid, integer, integer, text)', 'execute'), true, 'a signed-in person can create a link');
select is(has_function_privilege('authenticated', 'public.case_share_list()', 'execute'), true, 'and list their own');
select is(has_function_privilege('authenticated', 'public.case_share_revoke(uuid)', 'execute'), true, 'and revoke one');
select is(has_function_privilege('authenticated', 'public.case_share_resolve(text)', 'execute'), false, 'but never resolve a token themselves');
select is(has_function_privilege('app_system', 'public.case_share_resolve(text)', 'execute'), true, 'only the backend system role resolves a token');
select is(has_function_privilege('anon', 'public.case_share_resolve(text)', 'execute'), false, 'anon can never resolve a token');
select is(has_function_privilege('app_system', 'public.case_share_feedback_submit(text, text, text)', 'execute'), true, 'the system role records a rating');
select is(has_function_privilege('authenticated', 'public.case_share_feedback_submit(text, text, text)', 'execute'), false, 'a signed-in person cannot write a rating directly');
select is(has_function_privilege('authenticated', 'public.case_share_feedback_list()', 'execute'), true, 'the owner reads their own ratings');

-- ── behaviour, as the function owner (the test runs as a superuser; auth.uid() is set per block) ────────────
insert into auth.users (id) values ('aaaaaaaa-2222-4000-8000-000000000001'), ('aaaaaaaa-2222-4000-8000-000000000002');
insert into public.patients (id, owner_user_id, age_years, sex) values ('dddddddd-2222-4000-8000-000000000001', 'aaaaaaaa-2222-4000-8000-000000000001', 40, 'F');
insert into public.cases (id, owner_user_id, patient_id, code, concern) values ('bbbbbbbb-2222-4000-8000-000000000001', 'aaaaaaaa-2222-4000-8000-000000000001', 'dddddddd-2222-4000-8000-000000000001', 'AC-SHARE', 'c');
insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, status, orchestrator, finished_at)
  values ('eeeeeeee-2222-4000-8000-000000000001', 'aaaaaaaa-2222-4000-8000-000000000001', 'bbbbbbbb-2222-4000-8000-000000000001', 'case_analysis', '1', 'complete', 'n8n', now());
insert into public.analysis_artifacts (owner_user_id, case_id, run_id, kind, key, schema_version, status, payload)
  values ('aaaaaaaa-2222-4000-8000-000000000001', 'bbbbbbbb-2222-4000-8000-000000000001', 'eeeeeeee-2222-4000-8000-000000000001', 'case_report', '-', 'case_report.v3', 'ok', '{}');
-- a second, unfinished run with no case report yet: a link must be refused for it
insert into public.workflow_runs (id, owner_user_id, case_id, definition, definition_version, status, orchestrator)
  values ('eeeeeeee-2222-4000-8000-000000000002', 'aaaaaaaa-2222-4000-8000-000000000001', 'bbbbbbbb-2222-4000-8000-000000000001', 'case_analysis', '1', 'running', 'n8n');

select set_config('role', 'authenticated', true);
select set_config('request.jwt.claim.sub', 'aaaaaaaa-2222-4000-8000-000000000001', true);

select throws_ok(
  $$select public.case_share_create('bbbbbbbb-2222-4000-8000-000000000001', 'eeeeeeee-2222-4000-8000-000000000002')$$,
  'CS001', null, 'an unfinished run with no case report cannot be shared'
);
select is((select count(*)::int from public.case_share_list()), 0, 'the refused attempt created no row');

select id, token, expires_at from public.case_share_create(
  'bbbbbbbb-2222-4000-8000-000000000001', 'eeeeeeee-2222-4000-8000-000000000001', 24, 3, 'Dr Mehta'
) \gset share_
select ok(length(:'share_token') >= 40, 'the token has real entropy');
select is((select note from public.case_share_list() where id = :'share_id'), 'Dr Mehta', 'the owner''s private note is stored');
select is((select view_count from public.case_share_list() where id = :'share_id'), 0, 'a fresh link has no views');
-- the raw table is checked without any role switch: a superuser bypasses RLS (the point of the check below is that
-- 'authenticated' and 'app_system' cannot, already proved by the privilege checks at the top of this file)
reset role;
select is((select token_hash from public.case_share_links where id = :'share_id'), encode(sha256(convert_to(:'share_token', 'utf8')), 'hex'), 'only the hash is stored, never the raw token');
select set_config('role', 'authenticated', true);
select set_config('request.jwt.claim.sub', 'aaaaaaaa-2222-4000-8000-000000000001', true);

-- another account never sees or can touch someone else's link
select set_config('request.jwt.claim.sub', 'aaaaaaaa-2222-4000-8000-000000000002', true);
select is((select count(*)::int from public.case_share_list()), 0, 'a different account sees no links');
select is(public.case_share_revoke(:'share_id'::uuid), false, 'nor can revoke it');

select set_config('request.jwt.claim.sub', 'aaaaaaaa-2222-4000-8000-000000000001', true);
select is((select count(*)::int from public.case_share_list()), 1, 'the owner sees their own link');

-- resolving (as the system path would, after the HTTP route checks the token's shape)
reset role; -- case_share_resolve is granted to app_system only; the test exercises it as the bypass-RLS superuser,
            -- the way the backend's OWN system-role connection would (never a real 'authenticated' session, already
            -- disproved above: "but never resolve a token themselves")
select owner_user_id, case_id, run_id, case_report from public.case_share_resolve(:'share_token') \gset resolved_
select is(:'resolved_owner_user_id'::text, 'aaaaaaaa-2222-4000-8000-000000000001'::text, 'resolve returns the right owner');
select is(:'resolved_case_id'::text, 'bbbbbbbb-2222-4000-8000-000000000001'::text, 'and the right case');
select is(:'resolved_case_report'::text, '{}'::text, 'and the frozen case report payload (even though app_system cannot read it off analysis_artifacts directly for a finished run)');
select is((select count(*)::int from public.case_share_resolve('not-a-real-token-at-all')), 0, 'a wrong token resolves to nothing');
select set_config('role', 'authenticated', true);
select set_config('request.jwt.claim.sub', 'aaaaaaaa-2222-4000-8000-000000000001', true);
select is((select view_count from public.case_share_list() where id = :'share_id'), 1, 'resolving counts as one view');

-- feedback: written through the system path, read by the owner, never writable by the owner directly
reset role; -- feedback_submit is granted to app_system only; same reasoning as resolve, above
select public.case_share_feedback_submit(:'share_token', 'accurate', 'Matches what I would have said') as ok \gset fb_
select is(:'fb_ok'::text, 't'::text, 'feedback is recorded for a still-valid token');
select public.case_share_feedback_submit(:'share_token', 'needs_correction', null) as ok \gset fb2_
select is(:'fb2_ok'::text, 't'::text, 'a second rating replaces the first');
select throws_ok(
  $$select public.case_share_feedback_submit('not-a-real-token-at-all', 'not_a_real_rating', null)$$,
  'CS002', null, 'an unrecognised rating is refused'
);
select set_config('role', 'authenticated', true);
select set_config('request.jwt.claim.sub', 'aaaaaaaa-2222-4000-8000-000000000001', true);
select is((select rating from public.case_share_feedback_list() limit 1), 'needs_correction', 'the owner reads the latest rating');
select is((select count(*)::int from public.case_share_feedback_list()), 1, 'never more than one rating per link');

-- revoking: the owner revokes, then nothing resolves any more, and revoking twice is a no-op, not an error
select is(public.case_share_revoke(:'share_id'::uuid), true, 'the owner revokes their own link');
select is(public.case_share_revoke(:'share_id'::uuid), false, 'revoking an already-revoked link is a no-op, not an error');
reset role;
select is((select count(*)::int from public.case_share_resolve(:'share_token')), 0, 'a revoked link resolves to nothing');
select is(public.case_share_feedback_submit(:'share_token', 'accurate', null), false, 'a revoked link accepts no new feedback either');
select set_config('role', 'authenticated', true);
select set_config('request.jwt.claim.sub', 'aaaaaaaa-2222-4000-8000-000000000001', true);

-- an out-of-range expiry is CLAMPED to the 1-to-1440-hour window, never rejected or left unbounded
select id, token, expires_at from public.case_share_create(
  'bbbbbbbb-2222-4000-8000-000000000001', 'eeeeeeee-2222-4000-8000-000000000001', 100000
) \gset clamp_
select ok((:'clamp_expires_at'::timestamptz - now()) < interval '61 days', 'a huge requested lifetime is clamped to 60 days');
select ok((:'clamp_expires_at'::timestamptz - now()) > interval '59 days', 'not clamped down to nothing either');

-- a view cap of 1 is exhausted after one resolve
select id, token from public.case_share_create(
  'bbbbbbbb-2222-4000-8000-000000000001', 'eeeeeeee-2222-4000-8000-000000000001', 24, 1
) \gset cap_
reset role;
select is((select count(*)::int from public.case_share_resolve(:'cap_token')), 1, 'the first view resolves');
select is((select count(*)::int from public.case_share_resolve(:'cap_token')), 0, 'the second view is refused: the cap is reached');

-- deleting the case removes its links (on delete cascade, same as the rest of a person's data)
-- 3 rows exist by now: the revoked one, the clamped one and the capped one (revoking never deletes a row)
select is((select count(*)::int from public.case_share_links where case_id = 'bbbbbbbb-2222-4000-8000-000000000001'), 3, 'three links (one revoked) remain before the case is removed');
delete from public.cases where id = 'bbbbbbbb-2222-4000-8000-000000000001';
select is((select count(*)::int from public.case_share_links where case_id = 'bbbbbbbb-2222-4000-8000-000000000001'), 0, 'deleting the case deletes its share links');

select * from finish();
rollback;
