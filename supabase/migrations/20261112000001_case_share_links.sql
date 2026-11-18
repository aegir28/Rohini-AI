-- Doctor share links: a secure, no-login way to hand a finished review to a doctor who has never heard of this app.
-- ADDITIVE: two new tables and six functions; nothing existing is edited. Rollback: supabase/rollback/20261112000001_case_share_links.down.sql.
--
--   * case_share_links: one row per link the PERSON creates for one of their own FINISHED runs. The table has NO
--     direct grants: every read and write goes through a SECURITY DEFINER function below. The raw token is never
--     stored, only its SHA-256 hash (same pattern as push_devices); the function that creates a link returns the raw
--     token exactly once, to the owner, and it cannot be recovered from the database afterwards. A link has an
--     expiry (owner-chosen, capped at 60 days), an optional view cap, and can be revoked at any time. Deleting the
--     account or the case deletes its links (on delete cascade).
--   * case_share_feedback: at most one anonymous rating per link, from whoever opened it (a doctor is never asked to
--     sign in or give a name). The person who made the link can read the rating on their own links; nobody else can.
--   * case_share_create: the signed-in person (auth.uid()) makes a link for one of their OWN finished runs of their
--     own case; returns the raw token once. Fails if the run is not theirs, not finished, or has no case report yet.
--   * case_share_list / case_share_revoke: the signed-in person manages their own links (never the raw token again).
--   * case_share_resolve: given a raw token, returns which run it points to if the link is valid (not revoked, not
--     expired, not over its view cap), and counts the view. Granted ONLY to app_system: a raw anonymous database
--     client can never call this, only the backend process, over its own system-role connection, after its own
--     unauthenticated HTTP route hashes and checks the token shape first.
--   * case_share_feedback_submit / case_share_feedback_list: a doctor's rating is written through the system path
--     (same unauthenticated route, same token check as resolve); the owner reads it as themselves.

create table public.case_share_links (
  id             uuid primary key default gen_random_uuid(),
  owner_user_id  uuid not null references auth.users (id) on delete cascade,
  case_id        uuid not null,
  run_id         uuid not null,
  token_hash     text not null unique check (token_hash ~ '^[0-9a-f]{64}$'),
  -- The person's own private label for the link ("Dr Mehta - cardiologist"), never shown to whoever opens it.
  note           text check (note is null or char_length(note) <= 200),
  created_at     timestamptz not null default now(),
  expires_at     timestamptz not null check (expires_at > created_at and expires_at <= created_at + interval '60 days'),
  revoked_at     timestamptz,
  max_views      integer check (max_views is null or max_views between 1 and 1000),
  view_count     integer not null default 0 check (view_count >= 0),
  last_viewed_at timestamptz,
  constraint case_share_links_run_same_case_owner foreign key (run_id, case_id, owner_user_id)
    references public.workflow_runs (id, case_id, owner_user_id) on delete cascade
);
create index case_share_links_owner_idx on public.case_share_links (owner_user_id, created_at desc);
alter table public.case_share_links enable row level security;
alter table public.case_share_links force row level security;
revoke all on public.case_share_links from public, anon, authenticated, service_role;

create table public.case_share_feedback (
  id          uuid primary key default gen_random_uuid(),
  link_id     uuid not null unique references public.case_share_links (id) on delete cascade,
  owner_user_id uuid not null,
  case_id     uuid not null,
  -- The doctor's own read of the report, never the person's. Three fixed options: never a free-form verdict field.
  rating      text not null check (rating in ('accurate', 'needs_correction', 'not_useful')),
  note        text check (note is null or char_length(note) <= 500),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
create index case_share_feedback_owner_idx on public.case_share_feedback (owner_user_id, created_at desc);
alter table public.case_share_feedback enable row level security;
alter table public.case_share_feedback force row level security;
revoke all on public.case_share_feedback from public, anon, authenticated, service_role;

-- Returns the raw token ONCE. p_hours: how long the link lives (1 to 1440; default 14 days). p_max_views: optional cap.
create or replace function public.case_share_create(
  p_case_id uuid, p_run_id uuid, p_hours integer default 336, p_max_views integer default null, p_note text default null
) returns table (id uuid, token text, expires_at timestamptz)
language plpgsql security definer set search_path = '' as $$
declare
  v_owner uuid := auth.uid();
  v_token text;
  v_hours integer := greatest(1, least(coalesce(p_hours, 336), 1440));
begin
  if v_owner is null then
    raise exception 'not signed in' using errcode = '28000';
  end if;
  if not exists (
    select 1 from public.workflow_runs r
     where r.id = p_run_id and r.case_id = p_case_id and r.owner_user_id = v_owner
       and r.status in ('complete', 'partial')
  ) then
    raise exception 'run_not_shareable' using errcode = 'CS001';
  end if;
  if not exists (
    select 1 from public.analysis_artifacts a where a.run_id = p_run_id and a.kind = 'case_report'
  ) then
    raise exception 'run_not_shareable' using errcode = 'CS001';
  end if;
  -- URL-safe base64 of 32 random bytes (256 bits): '+'->'-', '/'->'_', and '=' padding is dropped outright
  -- (translate() removes a "from" character that has no matching "to" character).
  v_token := translate(encode(extensions.gen_random_bytes(32), 'base64'), '+/=', '-_');
  return query
    insert into public.case_share_links (owner_user_id, case_id, run_id, token_hash, note, expires_at, max_views)
    values (
      v_owner, p_case_id, p_run_id, encode(sha256(convert_to(v_token, 'utf8')), 'hex'),
      nullif(p_note, ''), now() + make_interval(hours => v_hours), p_max_views
    )
    returning case_share_links.id, v_token, case_share_links.expires_at;
end $$;
revoke all on function public.case_share_create(uuid, uuid, integer, integer, text) from public, anon, authenticated, service_role;
grant execute on function public.case_share_create(uuid, uuid, integer, integer, text) to authenticated;

create or replace function public.case_share_list()
returns table (
  id uuid, case_id uuid, run_id uuid, note text, created_at timestamptz, expires_at timestamptz,
  revoked_at timestamptz, max_views integer, view_count integer, last_viewed_at timestamptz
)
language sql stable security definer set search_path = '' as $$
  select l.id, l.case_id, l.run_id, l.note, l.created_at, l.expires_at, l.revoked_at, l.max_views, l.view_count, l.last_viewed_at
    from public.case_share_links l
   where l.owner_user_id = auth.uid()
   order by l.created_at desc
   limit 100
$$;
revoke all on function public.case_share_list() from public, anon, authenticated, service_role;
grant execute on function public.case_share_list() to authenticated;

create or replace function public.case_share_revoke(p_id uuid) returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  update public.case_share_links set revoked_at = now()
   where id = p_id and owner_user_id = auth.uid() and revoked_at is null;
  return found;
end $$;
revoke all on function public.case_share_revoke(uuid) from public, anon, authenticated, service_role;
grant execute on function public.case_share_revoke(uuid) to authenticated;

-- One answer for every failure (never found, expired, revoked, over its view cap): zero rows. No oracle for
-- guessing. Returns the frozen case_report.v3 payload too (as of the run the link was made for), in the same call:
-- app_system's existing grant on analysis_artifacts only covers runs an n8n workflow is ACTIVELY driving, never a
-- finished one, so a second, narrowly-scoped read happens here, inside the one function that already proved the
-- token is valid, rather than widening that grant for every other system-path caller.
create or replace function public.case_share_resolve(p_token text)
returns table (owner_user_id uuid, case_id uuid, run_id uuid, case_report jsonb)
language plpgsql security definer set search_path = '' as $$
declare
  v_hash text := encode(sha256(convert_to(p_token, 'utf8')), 'hex');
  v_link record;
begin
  update public.case_share_links l
     set view_count = l.view_count + 1, last_viewed_at = now()
   where l.token_hash = v_hash
     and l.revoked_at is null
     and l.expires_at > now()
     and (l.max_views is null or l.view_count < l.max_views)
  returning l.owner_user_id, l.case_id, l.run_id into v_link;
  if not found then
    return;
  end if;
  return query
    select v_link.owner_user_id, v_link.case_id, v_link.run_id, a.payload
      from public.analysis_artifacts a
     where a.run_id = v_link.run_id and a.kind = 'case_report'
     limit 1;
end $$;
revoke all on function public.case_share_resolve(text) from public, anon, authenticated, service_role;
grant execute on function public.case_share_resolve(text) to app_system;

-- Upsert so a second rating replaces the first (one rating per link, always the latest).
create or replace function public.case_share_feedback_submit(p_token text, p_rating text, p_note text default null)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  v_hash text := encode(sha256(convert_to(p_token, 'utf8')), 'hex');
  v_link record;
begin
  if p_rating not in ('accurate', 'needs_correction', 'not_useful') then
    raise exception 'invalid_rating' using errcode = 'CS002';
  end if;
  select l.id, l.owner_user_id, l.case_id into v_link
    from public.case_share_links l
   where l.token_hash = v_hash and l.revoked_at is null and l.expires_at > now();
  if not found then
    return false;
  end if;
  insert into public.case_share_feedback (link_id, owner_user_id, case_id, rating, note)
    values (v_link.id, v_link.owner_user_id, v_link.case_id, p_rating, nullif(p_note, ''))
  on conflict (link_id) do update set rating = excluded.rating, note = excluded.note, updated_at = now();
  return true;
end $$;
revoke all on function public.case_share_feedback_submit(text, text, text) from public, anon, authenticated, service_role;
grant execute on function public.case_share_feedback_submit(text, text, text) to app_system;

create or replace function public.case_share_feedback_list()
returns table (link_id uuid, case_id uuid, rating text, note text, created_at timestamptz)
language sql stable security definer set search_path = '' as $$
  select f.link_id, f.case_id, f.rating, f.note, f.created_at
    from public.case_share_feedback f
   where f.owner_user_id = auth.uid()
   order by f.created_at desc
   limit 100
$$;
revoke all on function public.case_share_feedback_list() from public, anon, authenticated, service_role;
grant execute on function public.case_share_feedback_list() to authenticated;
