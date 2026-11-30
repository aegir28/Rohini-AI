-- Row-level security on EVERY table (threat T2) and a two-role model (review H9, M6):
--   anon           : no access at all (only the share_lookup() function).
--   authenticated  : SELECT its OWN rows only. No INSERT/UPDATE/DELETE: a user token that reaches PostgREST or SQL
--                    cannot edit budgets, states, jobs, checkpoints or share links.
--   rohini_backend : the server's role (login roles are GRANTed this role). Full DML, but still restricted to the
--                    caller's own rows through the policy on public.rohini_uid() (custom setting rohini.uid, which an
--                    end user cannot make the backend read). Job recovery uses a SECURITY DEFINER function.
-- Supabase provides anon, authenticated and auth.uid(). FORCE applies RLS to the table owner too.

DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'rohini_backend') THEN CREATE ROLE rohini_backend NOLOGIN; END IF;
END $$;
GRANT USAGE ON SCHEMA public TO rohini_backend;

CREATE OR REPLACE FUNCTION public.rohini_uid() RETURNS text LANGUAGE sql STABLE SET search_path = pg_catalog AS $$
  SELECT nullif(current_setting('rohini.uid', true), '')
$$;
REVOKE ALL ON FUNCTION public.rohini_uid() FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.rohini_uid() TO rohini_backend;

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['cases','documents','record_items','runs','checkpoints','jobs','traces',
                           'share_links','case_budget','user_budget','rate_events']
  LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE public.%I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS p_owner ON public.%I', t);
    EXECUTE format('DROP POLICY IF EXISTS p_owner_select ON public.%I', t);
    EXECUTE format('DROP POLICY IF EXISTS p_backend ON public.%I', t);
    EXECUTE format('CREATE POLICY p_owner_select ON public.%I FOR SELECT TO authenticated USING (user_id = auth.uid()::text)', t);
    EXECUTE format('CREATE POLICY p_backend ON public.%I FOR ALL TO rohini_backend '
                   'USING (user_id = public.rohini_uid()) WITH CHECK (user_id = public.rohini_uid())', t);
    EXECUTE format('REVOKE ALL ON public.%I FROM PUBLIC, anon, authenticated', t);
    EXECUTE format('GRANT SELECT ON public.%I TO authenticated', t);
    EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.%I TO rohini_backend', t);
  END LOOP;
END $$;

-- Public share read: the only way an unauthenticated caller touches data. Returns the snapshot for ONE valid
-- (unexpired, unrevoked) token hash. Rows can only be written by the backend role, so they cannot be forged by users.
-- Explicit REVOKE from anon/authenticated too: Supabase default privileges grant EXECUTE on new functions to them directly.
CREATE OR REPLACE FUNCTION public.share_lookup(p_token_hash text)
RETURNS text LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
  SELECT result_json FROM public.share_links
  WHERE token_hash = p_token_hash AND revoked = 0 AND expires_at > extract(epoch from now())
$$;
REVOKE ALL ON FUNCTION public.share_lookup(text) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.share_lookup(text) TO anon, authenticated, rohini_backend;

-- Startup job recovery sees every user's unfinished jobs through a narrow SECURITY DEFINER function that returns NO payload.
-- Only the backend role may call it (explicit REVOKE from PUBLIC, anon and authenticated).
DROP FUNCTION IF EXISTS public.list_unfinished_jobs();
CREATE FUNCTION public.list_unfinished_jobs()
RETURNS TABLE (job_id text, user_id text, case_id text, attempts integer, state text)
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
  SELECT j.job_id, j.user_id, j.case_id, j.attempts, j.state FROM public.jobs j
  WHERE j.state IN ('queued','running') ORDER BY j.created_at
$$;
REVOKE ALL ON FUNCTION public.list_unfinished_jobs() FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.list_unfinished_jobs() TO rohini_backend;
