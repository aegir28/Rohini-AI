-- Row-level security on EVERY table (threat T2). Owner = auth.uid(). anon has no policy => no access.
-- Supabase provides roles anon/authenticated and auth.uid(). FORCE makes it apply to the table owner too.

DO $$
DECLARE t text;
BEGIN
  FOREACH t IN ARRAY ARRAY['cases','documents','record_items','runs','checkpoints','jobs','traces',
                           'share_links','case_budget','user_budget','rate_events']
  LOOP
    EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', t);
    EXECUTE format('ALTER TABLE public.%I FORCE ROW LEVEL SECURITY', t);
    EXECUTE format('DROP POLICY IF EXISTS p_owner ON public.%I', t);
    EXECUTE format('CREATE POLICY p_owner ON public.%I FOR ALL TO authenticated '
                   'USING (user_id = auth.uid()::text) WITH CHECK (user_id = auth.uid()::text)', t);
    EXECUTE format('REVOKE ALL ON public.%I FROM anon', t);
    EXECUTE format('GRANT SELECT, INSERT, UPDATE, DELETE ON public.%I TO authenticated', t);
  END LOOP;
END $$;

-- Public share read: the only way an unauthenticated caller touches data. Returns the snapshot for ONE valid
-- (unexpired, unrevoked) token hash and nothing else.
CREATE OR REPLACE FUNCTION public.share_lookup(p_token_hash text)
RETURNS text LANGUAGE sql SECURITY DEFINER SET search_path = public AS $$
  SELECT result_json FROM share_links
  WHERE token_hash = p_token_hash AND revoked = 0 AND expires_at > extract(epoch from now())
$$;
REVOKE ALL ON FUNCTION public.share_lookup(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.share_lookup(text) TO anon, authenticated;
