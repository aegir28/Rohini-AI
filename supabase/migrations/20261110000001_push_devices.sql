-- Push notifications (Android, Firebase Cloud Messaging): which phones to tell when a summary is ready.
-- ADDITIVE: one new table and four functions; nothing existing is edited. Rollback: supabase/rollback/20261110000001_push_devices.down.sql.
--   * push_devices: one row per phone (the Firebase registration token), owned by an account. The table has NO direct
--     grants: every read and write goes through a SECURITY DEFINER function below, so no role can list tokens by accident.
--     Deleting the account deletes its phones (on delete cascade), the same way the rest of the person's data goes.
--   * push_device_register / push_device_unregister: the signed-in person (auth.uid()) adds or removes THEIR OWN phone. A token
--     that moves to another account (sign out, sign in as someone else on the same phone) moves with it, so one phone never
--     gets two people's notices. At most 10 phones per account (the oldest are dropped).
--   * push_devices_for_owner / push_device_forget: the backend's system role (app_system) reads an owner's tokens to send,
--     and drops a token Firebase says is no longer valid.
-- The token itself is stored (Firebase needs it to send); a SHA-256 hash of it is the unique key. Tokens are never logged.

create table public.push_devices (
  id             uuid primary key default gen_random_uuid(),
  owner_user_id  uuid not null references auth.users (id) on delete cascade,
  token_hash     text not null unique check (token_hash ~ '^[0-9a-f]{64}$'),
  token          text not null check (char_length(token) between 20 and 4096),
  platform       text not null default 'android' check (platform in ('android')),
  locale         text not null default 'en' check (locale in ('en', 'hi', 'hinglish')),
  created_at     timestamptz not null default now(),
  last_seen_at   timestamptz not null default now()
);
create index push_devices_owner_idx on public.push_devices (owner_user_id, last_seen_at desc);
alter table public.push_devices enable row level security;
alter table public.push_devices force row level security;
revoke all on public.push_devices from public, anon, authenticated, service_role;

create or replace function public.push_device_register(p_token text, p_locale text) returns void
language plpgsql security definer set search_path = '' as $$
declare
  v_owner uuid := auth.uid();
  v_hash  text := encode(sha256(convert_to(p_token, 'utf8')), 'hex');
begin
  if v_owner is null then
    raise exception 'not signed in' using errcode = '28000';
  end if;
  insert into public.push_devices (owner_user_id, token_hash, token, locale)
    values (v_owner, v_hash, p_token, case when p_locale in ('en', 'hi', 'hinglish') then p_locale else 'en' end)
  on conflict (token_hash) do update
    set owner_user_id = excluded.owner_user_id, token = excluded.token, locale = excluded.locale, last_seen_at = now();
  delete from public.push_devices d
   where d.owner_user_id = v_owner
     and d.id not in (select id from public.push_devices where owner_user_id = v_owner order by last_seen_at desc limit 10);
end $$;
revoke all on function public.push_device_register(text, text) from public, anon, authenticated, service_role;
grant execute on function public.push_device_register(text, text) to authenticated;

create or replace function public.push_device_unregister(p_token text) returns void
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is null then
    raise exception 'not signed in' using errcode = '28000';
  end if;
  delete from public.push_devices
   where owner_user_id = auth.uid() and token_hash = encode(sha256(convert_to(p_token, 'utf8')), 'hex');
end $$;
revoke all on function public.push_device_unregister(text) from public, anon, authenticated, service_role;
grant execute on function public.push_device_unregister(text) to authenticated;

create or replace function public.push_devices_for_owner(p_owner uuid) returns table (token text, locale text)
language sql stable security definer set search_path = '' as $$
  select d.token, d.locale from public.push_devices d where d.owner_user_id = p_owner order by d.last_seen_at desc limit 10
$$;
revoke all on function public.push_devices_for_owner(uuid) from public, anon, authenticated, service_role;
grant execute on function public.push_devices_for_owner(uuid) to app_system;

create or replace function public.push_device_forget(p_token text) returns void
language sql security definer set search_path = '' as $$
  delete from public.push_devices where token_hash = encode(sha256(convert_to(p_token, 'utf8')), 'hex')
$$;
revoke all on function public.push_device_forget(text) from public, anon, authenticated, service_role;
grant execute on function public.push_device_forget(text) to app_system;
