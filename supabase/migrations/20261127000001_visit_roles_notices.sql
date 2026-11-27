-- Visit Flow v2, part 1 of 4: clinic roles, member invites, the in-app notices inbox, and a content-free audit trail.
-- Plan: company/product/visit-flow-v2-plan.md. API contract: company/engineering/visit-flow-api.md.
--   * ROLES: partner_members gains a role (owner, doctor, staff). Every existing member becomes an owner (until now an
--     administrator added them and they could do everything, so nothing is taken away). Only an owner manages members.
--   * INVITES: a clinic owner invites a person by email. The invite is always stored as pending and the invited person
--     accepts it after signing in, so the answer never says whether an email already has an account. Nothing is sent
--     from here: the owner tells the person.
--   * NOTICES: an in-app inbox for patients and clinic members (type, short title, short body, deep-link target, read
--     state). A notice never carries a name or anything about health. Rows are written by the booking functions in the
--     same transaction as the change they describe. The backend's system role reads the unsent ones to send a push.
--   * visit_audit: append-only, content-free (ids, an action word, a short code). No names, no notes, no health details.
-- Rollback: supabase/rollback/20261127000001_visit_roles_notices.down.sql.

-- ── audit trail (append-only, content-free) ───────────────────────────────────────────────────
create table public.visit_audit (
  id            uuid primary key default gen_random_uuid(),
  at            timestamptz not null default now(),
  actor_user_id uuid,
  partner_id    uuid,
  action        text not null check (action ~ '^[a-z_]{3,40}$'),
  target_type   text check (target_type is null or target_type ~ '^[a-z_]{1,40}$'),
  target_id     uuid,
  detail        text check (detail is null or detail ~ '^[a-z0-9_]{1,40}$')
);
create index visit_audit_partner_idx on public.visit_audit (partner_id, at desc);
create index visit_audit_target_idx on public.visit_audit (target_type, target_id);
alter table public.visit_audit enable row level security;
alter table public.visit_audit force row level security;
revoke all on public.visit_audit from public, anon, authenticated, service_role;

create or replace function app_private.visit_audit_is_append_only() returns trigger
language plpgsql set search_path = '' as $$
begin
  raise exception 'visit_audit is append-only' using errcode = '42501';
end $$;
create trigger visit_audit_no_update_delete before update or delete on public.visit_audit
  for each row execute function app_private.visit_audit_is_append_only();

-- Internal writer: only called from inside the functions in this and the next migrations.
create or replace function public.visit_audit_add(
  p_actor uuid, p_partner uuid, p_action text, p_target_type text, p_target uuid, p_detail text default null
) returns void
language sql security definer set search_path = '' as $$
  insert into public.visit_audit (actor_user_id, partner_id, action, target_type, target_id, detail)
  values (p_actor, p_partner, p_action, p_target_type, p_target, p_detail)
$$;

-- ── roles ─────────────────────────────────────────────────────────────────────────────────────
alter table public.partner_members
  add column role text not null default 'owner' check (role in ('owner', 'doctor', 'staff'));

-- The caller's role at a clinic, or null for a non-member.
create or replace function public.clinic_member_role(p_partner_id uuid)
returns text
language sql stable security definer set search_path = '' as $$
  select m.role from public.partner_members m where m.partner_id = p_partner_id and m.user_id = auth.uid()
$$;

-- ── invites ───────────────────────────────────────────────────────────────────────────────────
create table public.partner_invites (
  id          uuid primary key default gen_random_uuid(),
  partner_id  uuid not null references public.partners (id) on delete cascade,
  email       text not null check (email = lower(email) and email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' and char_length(email) <= 200),
  role        text not null check (role in ('owner', 'doctor', 'staff')),
  invited_by  uuid references auth.users (id) on delete set null,
  created_at  timestamptz not null default now(),
  expires_at  timestamptz not null default now() + interval '14 days',
  decided_at  timestamptz,
  status      text not null default 'pending' check (status in ('pending', 'accepted', 'declined', 'revoked'))
);
create unique index partner_invites_pending_uidx on public.partner_invites (partner_id, email) where status = 'pending';
create index partner_invites_email_idx on public.partner_invites (email) where status = 'pending';
alter table public.partner_invites enable row level security;
alter table public.partner_invites force row level security;
revoke all on public.partner_invites from public, anon, authenticated, service_role;

-- Owner only. A non-member gets NULL (never an error that says the clinic exists); a member who is not an owner is refused.
create or replace function public.clinic_member_invite(p_partner_id uuid, p_email text, p_role text)
returns uuid
language plpgsql security definer set search_path = '' as $$
declare
  v_role text := public.clinic_member_role(p_partner_id);
  v_email text := lower(trim(coalesce(p_email, '')));
  v_id uuid;
begin
  if auth.uid() is null then
    raise exception 'not signed in' using errcode = '28000';
  end if;
  if v_role is null then
    return null;
  end if;
  if v_role <> 'owner' then
    raise exception 'clinic_owner_required' using errcode = 'VF001';
  end if;
  if p_role not in ('owner', 'doctor', 'staff') or v_email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' or char_length(v_email) > 200 then
    raise exception 'invite_invalid' using errcode = 'VF002';
  end if;
  if (select count(*) from public.partner_members m where m.partner_id = p_partner_id)
     + (select count(*) from public.partner_invites i where i.partner_id = p_partner_id and i.status = 'pending' and i.expires_at > now()) >= 25 then
    raise exception 'too_many_members' using errcode = 'VF003';
  end if;
  -- an expired pending invite for the same address is replaced
  update public.partner_invites set status = 'revoked', decided_at = now()
   where partner_id = p_partner_id and email = v_email and status = 'pending' and expires_at <= now();
  insert into public.partner_invites (partner_id, email, role, invited_by)
  values (p_partner_id, v_email, p_role, auth.uid())
  on conflict (partner_id, email) where status = 'pending' do update set role = excluded.role, expires_at = now() + interval '14 days'
  returning id into v_id;
  perform public.visit_audit_add(auth.uid(), p_partner_id, 'member_invited', 'invite', v_id, p_role);
  return v_id;
end $$;

create or replace function public.clinic_invites_list(p_partner_id uuid)
returns table (id uuid, email text, role text, status text, created_at timestamptz, expires_at timestamptz)
language sql stable security definer set search_path = '' as $$
  select i.id, i.email, i.role, i.status, i.created_at, i.expires_at
    from public.partner_invites i
   where i.partner_id = p_partner_id and public.clinic_member_role(p_partner_id) = 'owner' and i.status = 'pending'
   order by i.created_at desc
   limit 100
$$;

create or replace function public.clinic_invite_revoke(p_partner_id uuid, p_id uuid)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if public.clinic_member_role(p_partner_id) is distinct from 'owner' then
    return false;
  end if;
  update public.partner_invites set status = 'revoked', decided_at = now()
   where id = p_id and partner_id = p_partner_id and status = 'pending';
  if found then
    perform public.visit_audit_add(auth.uid(), p_partner_id, 'invite_revoked', 'invite', p_id);
  end if;
  return found;
end $$;

-- The invites waiting for the signed-in person (matched on the email of their own account).
create or replace function public.clinic_my_invites()
returns table (id uuid, clinic_label text, role text, expires_at timestamptz)
language sql stable security definer set search_path = '' as $$
  select i.id, p.label, i.role, i.expires_at
    from public.partner_invites i
    join public.partners p on p.id = i.partner_id and p.active
    join auth.users u on lower(u.email) = i.email
   where u.id = auth.uid() and i.status = 'pending' and i.expires_at > now()
   order by i.created_at desc
$$;

create or replace function public.clinic_invite_respond(p_id uuid, p_accept boolean)
returns boolean
language plpgsql security definer set search_path = '' as $$
declare
  i public.partner_invites%rowtype;
begin
  select x.* into i from public.partner_invites x
    join auth.users u on lower(u.email) = x.email
   where x.id = p_id and u.id = auth.uid() and x.status = 'pending' and x.expires_at > now()
   for update of x;
  if not found then
    return false;
  end if;
  if p_accept then
    insert into public.partner_members (partner_id, user_id, role) values (i.partner_id, auth.uid(), i.role)
    on conflict (partner_id, user_id) do update set role = excluded.role;
    update public.partner_invites set status = 'accepted', decided_at = now() where id = i.id;
    perform public.visit_audit_add(auth.uid(), i.partner_id, 'invite_accepted', 'invite', i.id, i.role);
  else
    update public.partner_invites set status = 'declined', decided_at = now() where id = i.id;
    perform public.visit_audit_add(auth.uid(), i.partner_id, 'invite_declined', 'invite', i.id);
  end if;
  return true;
end $$;

-- Owner only: who is on the team. (The email shown is the member's sign-in address; the owner invited that address.)
create or replace function public.clinic_members_list(p_partner_id uuid)
returns table (user_id uuid, email text, role text, created_at timestamptz, is_me boolean)
language sql stable security definer set search_path = '' as $$
  select m.user_id, u.email::text, m.role, m.created_at, m.user_id = auth.uid()
    from public.partner_members m
    join auth.users u on u.id = m.user_id
   where m.partner_id = p_partner_id and public.clinic_member_role(p_partner_id) = 'owner'
   order by m.created_at
$$;

create or replace function public.clinic_member_set_role(p_partner_id uuid, p_user_id uuid, p_role text)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if public.clinic_member_role(p_partner_id) is distinct from 'owner' then
    return false;
  end if;
  if p_role not in ('owner', 'doctor', 'staff') then
    raise exception 'invite_invalid' using errcode = 'VF002';
  end if;
  if p_role <> 'owner'
     and exists (select 1 from public.partner_members m where m.partner_id = p_partner_id and m.user_id = p_user_id and m.role = 'owner')
     and (select count(*) from public.partner_members m where m.partner_id = p_partner_id and m.role = 'owner') <= 1 then
    raise exception 'clinic_last_owner' using errcode = 'VF004';
  end if;
  update public.partner_members set role = p_role where partner_id = p_partner_id and user_id = p_user_id;
  if found then
    perform public.visit_audit_add(auth.uid(), p_partner_id, 'member_role_set', 'member', p_user_id, p_role);
  end if;
  return found;
end $$;

create or replace function public.clinic_member_remove(p_partner_id uuid, p_user_id uuid)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if public.clinic_member_role(p_partner_id) is distinct from 'owner' then
    return false;
  end if;
  if exists (select 1 from public.partner_members m where m.partner_id = p_partner_id and m.user_id = p_user_id and m.role = 'owner')
     and (select count(*) from public.partner_members m where m.partner_id = p_partner_id and m.role = 'owner') <= 1 then
    raise exception 'clinic_last_owner' using errcode = 'VF004';
  end if;
  delete from public.partner_members where partner_id = p_partner_id and user_id = p_user_id;
  if found then
    perform public.visit_audit_add(auth.uid(), p_partner_id, 'member_removed', 'member', p_user_id);
  end if;
  return found;
end $$;

-- The caller's role at each clinic they belong to. (clinic_my is left exactly as it was so an older backend keeps working.)
create or replace function public.clinic_my_roles()
returns table (partner_id uuid, role text)
language sql stable security definer set search_path = '' as $$
  select m.partner_id, m.role from public.partner_members m
    join public.partners p on p.id = m.partner_id and p.active
   where m.user_id = auth.uid()
$$;

-- ── notices: the in-app inbox ─────────────────────────────────────────────────────────────────
create table public.notices (
  id          uuid primary key default gen_random_uuid(),
  user_id     uuid not null references auth.users (id) on delete cascade,
  audience    text not null check (audience in ('patient', 'clinic')),
  partner_id  uuid references public.partners (id) on delete cascade,
  type        text not null check (type in (
    'new_request', 'confirmed', 'declined', 'proposed_other_time', 'proposal_accepted', 'proposal_declined',
    'cancelled_by_patient', 'cancelled_by_clinic', 'expired', 'share_revoked'
  )),
  title       text not null check (char_length(title) between 1 and 80),
  body        text not null check (char_length(body) between 1 and 240),
  target_kind text not null check (target_kind in ('booking', 'clinic_request', 'shares')),
  target_id   uuid,
  created_at  timestamptz not null default now(),
  read_at     timestamptz,
  pushed_at   timestamptz
);
create index notices_user_idx on public.notices (user_id, created_at desc);
create index notices_unread_idx on public.notices (user_id) where read_at is null;
create index notices_unpushed_idx on public.notices (created_at) where pushed_at is null;
alter table public.notices enable row level security;
alter table public.notices force row level security;
revoke all on public.notices from public, anon, authenticated, service_role;

-- Internal writers (no grants). The text passed in must carry no name and nothing about health: callers use fixed wording.
create or replace function public.visit_notice_emit(
  p_user uuid, p_audience text, p_partner uuid, p_type text, p_title text, p_body text, p_kind text, p_target uuid
) returns void
language sql security definer set search_path = '' as $$
  insert into public.notices (user_id, audience, partner_id, type, title, body, target_kind, target_id)
  values (p_user, p_audience, p_partner, p_type, p_title, p_body, p_kind, p_target)
$$;

-- One clinic-side notice for every member of the clinic (except the person who just acted, if given).
create or replace function public.visit_notice_members(
  p_partner uuid, p_except uuid, p_type text, p_title text, p_body text, p_target uuid
) returns void
language sql security definer set search_path = '' as $$
  insert into public.notices (user_id, audience, partner_id, type, title, body, target_kind, target_id)
  select m.user_id, 'clinic', p_partner, p_type, p_title, p_body, 'clinic_request', p_target
    from public.partner_members m
   where m.partner_id = p_partner and m.user_id is distinct from p_except
$$;

create or replace function public.notices_list(
  p_audience text default null, p_unread_only boolean default false, p_limit integer default 30, p_before timestamptz default null
)
returns table (
  id uuid, audience text, partner_id uuid, type text, title text, body text, target_kind text, target_id uuid,
  created_at timestamptz, read_at timestamptz
)
language sql stable security definer set search_path = '' as $$
  select n.id, n.audience, n.partner_id, n.type, n.title, n.body, n.target_kind, n.target_id, n.created_at, n.read_at
    from public.notices n
   where n.user_id = auth.uid()
     and (p_audience is null or n.audience = p_audience)
     and (n.partner_id is null or n.audience = 'patient' or exists (
            select 1 from public.partner_members m where m.partner_id = n.partner_id and m.user_id = auth.uid()))
     and (not coalesce(p_unread_only, false) or n.read_at is null)
     and (p_before is null or n.created_at < p_before)
   order by n.created_at desc, n.id desc
   limit least(greatest(coalesce(p_limit, 30), 1), 100)
$$;

create or replace function public.notices_unread_count(p_audience text default null)
returns integer
language sql stable security definer set search_path = '' as $$
  select count(*)::int
    from public.notices n
   where n.user_id = auth.uid() and n.read_at is null
     and (p_audience is null or n.audience = p_audience)
     and (n.partner_id is null or n.audience = 'patient' or exists (
            select 1 from public.partner_members m where m.partner_id = n.partner_id and m.user_id = auth.uid()))
$$;

create or replace function public.notices_mark_read(p_ids uuid[])
returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_n integer;
begin
  update public.notices set read_at = now()
   where user_id = auth.uid() and read_at is null and id = any(coalesce(p_ids, '{}'::uuid[]));
  get diagnostics v_n = row_count;
  return v_n;
end $$;

create or replace function public.notices_mark_all_read(p_audience text default null)
returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_n integer;
begin
  update public.notices set read_at = now()
   where user_id = auth.uid() and read_at is null and (p_audience is null or audience = p_audience);
  get diagnostics v_n = row_count;
  return v_n;
end $$;

-- For the backend's system role: notices not yet pushed (only recent ones, so switching push on never floods old notices).
create or replace function public.notices_push_pending(p_limit integer default 200)
returns table (id uuid, user_id uuid, type text, target_kind text, target_id uuid)
language sql stable security definer set search_path = '' as $$
  select n.id, n.user_id, n.type, n.target_kind, n.target_id
    from public.notices n
   where n.pushed_at is null and n.created_at > now() - interval '15 minutes'
   order by n.created_at
   limit least(greatest(coalesce(p_limit, 200), 1), 1000)
$$;

create or replace function public.notices_mark_pushed(p_ids uuid[])
returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_n integer;
begin
  update public.notices set pushed_at = now() where pushed_at is null and id = any(coalesce(p_ids, '{}'::uuid[]));
  get diagnostics v_n = row_count;
  return v_n;
end $$;

-- Read notices older than p_days are removed (a retention setting for the backend's sweep).
create or replace function public.notices_purge(p_days integer default 90)
returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_n integer;
begin
  delete from public.notices where created_at < now() - make_interval(days => greatest(coalesce(p_days, 90), 7));
  get diagnostics v_n = row_count;
  return v_n;
end $$;

-- ── grants ────────────────────────────────────────────────────────────────────────────────────
revoke all on function
  public.visit_audit_add(uuid, uuid, text, text, uuid, text), public.clinic_member_role(uuid),
  public.clinic_member_invite(uuid, text, text), public.clinic_invites_list(uuid), public.clinic_invite_revoke(uuid, uuid),
  public.clinic_my_invites(), public.clinic_invite_respond(uuid, boolean), public.clinic_members_list(uuid),
  public.clinic_member_set_role(uuid, uuid, text), public.clinic_member_remove(uuid, uuid), public.clinic_my_roles(),
  public.visit_notice_emit(uuid, text, uuid, text, text, text, text, uuid),
  public.visit_notice_members(uuid, uuid, text, text, text, uuid),
  public.notices_list(text, boolean, integer, timestamptz), public.notices_unread_count(text),
  public.notices_mark_read(uuid[]), public.notices_mark_all_read(text),
  public.notices_push_pending(integer), public.notices_mark_pushed(uuid[]), public.notices_purge(integer)
  from public, anon, authenticated, service_role;

grant execute on function
  public.clinic_member_invite(uuid, text, text), public.clinic_invites_list(uuid), public.clinic_invite_revoke(uuid, uuid),
  public.clinic_my_invites(), public.clinic_invite_respond(uuid, boolean), public.clinic_members_list(uuid),
  public.clinic_member_set_role(uuid, uuid, text), public.clinic_member_remove(uuid, uuid), public.clinic_my_roles(),
  public.notices_list(text, boolean, integer, timestamptz), public.notices_unread_count(text),
  public.notices_mark_read(uuid[]), public.notices_mark_all_read(text)
  to authenticated;
grant execute on function
  public.notices_push_pending(integer), public.notices_mark_pushed(uuid[]), public.notices_purge(integer)
  to app_system;
-- visit_audit_add, clinic_member_role, visit_notice_emit and visit_notice_members are internal helpers, called only from
-- inside the functions in these migrations (which run as their owner).
