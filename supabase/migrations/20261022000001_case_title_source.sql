-- Case titles from the main problem (additive).
--   * cases.title_source: 'auto' (Agent Jenny named the case) or 'user' (the person renamed it). Existing rows are 'auto';
--     a rename from now on is 'user' and is never overwritten.
--   * set_auto_case_title: after a review, Agent Jenny may replace an AUTO title with one made from the main problems and the
--     case's own creation date ("Fever and cough (13 Oct)"). It touches only the title of a case whose title_source is
--     'auto'; only app_system may execute it. It writes no medical text: the backend passes a short name made from
--     the case's own symptom names.
-- Rollback: supabase/rollback/20261022000001_case_title_source.down.sql

alter table public.cases
  add column title_source text not null default 'auto' check (title_source in ('auto', 'user'));

create function public.set_auto_case_title(p_case uuid, p_base text) returns boolean
language plpgsql security definer set search_path = '' as $$
declare v_title text;
begin
  v_title := left(trim(p_base), 100);
  if v_title is null or char_length(v_title) < 2 then
    return false;
  end if;
  update public.cases
     set title = v_title || ' (' || to_char(created_at, 'FMDD Mon') || ')'
   where id = p_case and title_source = 'auto' and deletion_requested_at is null;
  return found;
end $$;

revoke all on function public.set_auto_case_title(uuid, text) from public, anon, authenticated, service_role;
grant execute on function public.set_auto_case_title(uuid, text) to app_system;
