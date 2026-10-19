-- Usage credits. One credit pays for one analysis. Every account gets a small signup grant (the default is 1,
-- adjustable in credit_settings), more can be bought (Razorpay, INR), and a failed analysis is refunded.
--   * credit_ledger: append-only; the balance is the sum of an owner's rows. A person may READ their own rows;
--     nobody can write a row except the SECURITY DEFINER functions below, which only app_system may execute.
--     (ref is unique per owner, so a retried grant, spend, refund or payment is applied once.)
--   * credit_orders: one row per purchase attempt (provider order id, quantity, amount in paise, paid or not).
--     Readable by its owner; written only by the functions below.
--   * credit_settings: one row, the signup grant.
-- Additive only. Rollback: supabase/rollback/20261030000001_credits.down.sql.

create table public.credit_settings (
  id             boolean primary key default true check (id),
  signup_credits integer not null default 1 check (signup_credits between 0 and 100),
  updated_at     timestamptz not null default now()
);
insert into public.credit_settings default values;
alter table public.credit_settings enable row level security;
alter table public.credit_settings force row level security;
revoke all on public.credit_settings from public, anon, authenticated, service_role;

create table public.credit_orders (
  id                uuid primary key default gen_random_uuid(),
  owner_user_id     uuid not null references auth.users (id) on delete cascade,
  provider          text not null default 'razorpay' check (provider in ('razorpay')),
  provider_order_id text not null,
  quantity          integer not null check (quantity between 1 and 100),
  amount_paise      integer not null check (amount_paise > 0),
  currency          text not null default 'INR' check (currency = 'INR'),
  status            text not null default 'created' check (status in ('created', 'paid')),
  payment_id        text,
  created_at        timestamptz not null default now(),
  paid_at           timestamptz,
  constraint credit_orders_provider_order_key unique (provider, provider_order_id),
  constraint credit_orders_paid_has_payment check (status <> 'paid' or (payment_id is not null and paid_at is not null))
);
create index credit_orders_owner_idx on public.credit_orders (owner_user_id, created_at desc);

create table public.credit_ledger (
  id            uuid primary key default gen_random_uuid(),
  seq           bigint generated always as identity,
  owner_user_id uuid not null references auth.users (id) on delete cascade,
  delta         integer not null check (delta <> 0 and delta between -1000 and 1000),
  reason        text not null check (reason in ('signup', 'purchase', 'analysis', 'refund', 'admin_grant', 'admin_adjust')),
  ref           text not null check (char_length(ref) between 1 and 200),
  note          text check (note is null or char_length(note) <= 300),
  created_at    timestamptz not null default now(),
  constraint credit_ledger_owner_ref_key unique (owner_user_id, ref)
);
create index credit_ledger_owner_idx on public.credit_ledger (owner_user_id, seq);

create or replace function app_private.credit_ledger_append_only() returns trigger
language plpgsql set search_path = '' as $$
begin
  raise exception 'credit_ledger is append-only' using errcode = '42501';
end $$;
revoke all on function app_private.credit_ledger_append_only() from public;
create trigger credit_ledger_no_update before update on public.credit_ledger
  for each row execute function app_private.credit_ledger_append_only();

alter table public.credit_orders enable row level security;
alter table public.credit_orders force row level security;
alter table public.credit_ledger enable row level security;
alter table public.credit_ledger force row level security;
revoke all on public.credit_orders, public.credit_ledger from public, anon, authenticated, service_role;
grant select on public.credit_orders, public.credit_ledger to authenticated;
create policy credit_orders_select_own on public.credit_orders for select to authenticated
  using (owner_user_id = (select auth.uid()));
create policy credit_ledger_select_own on public.credit_ledger for select to authenticated
  using (owner_user_id = (select auth.uid()));

-- ── the only writers ────────────────────────────────────────────────────────────────────────────
-- Applies one ledger row and returns the new balance. A row with a ref already used for this owner changes nothing
-- (the balance is returned). A spend that would take the balance below zero raises `insufficient_credits` (CR001).
create or replace function public.credits_apply(
  p_owner uuid, p_delta integer, p_reason text, p_ref text, p_note text default null
) returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_balance integer;
begin
  perform pg_advisory_xact_lock(hashtextextended('credits:' || p_owner::text, 0));
  if exists (select 1 from public.credit_ledger where owner_user_id = p_owner and ref = p_ref) then
    return (select coalesce(sum(delta), 0)::integer from public.credit_ledger where owner_user_id = p_owner);
  end if;
  select coalesce(sum(delta), 0)::integer into v_balance from public.credit_ledger where owner_user_id = p_owner;
  if v_balance + p_delta < 0 then
    raise exception 'insufficient_credits' using errcode = 'CR001';
  end if;
  insert into public.credit_ledger (owner_user_id, delta, reason, ref, note) values (p_owner, p_delta, p_reason, p_ref, p_note);
  return v_balance + p_delta;
end $$;

-- Gives a failed analysis its credit back (once). Nothing happens when the run was never charged.
create or replace function public.credits_refund_run(p_run uuid) returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_owner uuid;
  v_delta integer;
begin
  select owner_user_id, -delta into v_owner, v_delta
    from public.credit_ledger where ref = 'run:' || p_run::text and reason = 'analysis' limit 1;
  if v_owner is null then
    return 0;
  end if;
  if exists (select 1 from public.credit_ledger where ref = 'refund:' || p_run::text) then
    return 0;  -- already given back
  end if;
  perform public.credits_apply(v_owner, v_delta, 'refund', 'refund:' || p_run::text, 'analysis did not finish');
  return v_delta;
end $$;

create or replace function public.credits_balance(p_owner uuid) returns integer
language sql stable security definer set search_path = '' as $$
  select coalesce(sum(delta), 0)::integer from public.credit_ledger where owner_user_id = p_owner
$$;

create or replace function public.credits_history(p_owner uuid, p_limit integer default 20)
returns table (delta integer, reason text, note text, created_at timestamptz)
language sql stable security definer set search_path = '' as $$
  select l.delta, l.reason, l.note, l.created_at from public.credit_ledger l
   where l.owner_user_id = p_owner order by l.seq desc limit least(greatest(p_limit, 1), 100)
$$;

create or replace function public.credit_order_create(
  p_owner uuid, p_provider_order_id text, p_quantity integer, p_amount_paise integer
) returns uuid
language sql security definer set search_path = '' as $$
  insert into public.credit_orders (owner_user_id, provider_order_id, quantity, amount_paise)
  values (p_owner, p_provider_order_id, p_quantity, p_amount_paise) returning id
$$;

-- Marks an order paid and adds its credits, exactly once however many times it is called (the browser's confirmation
-- and the provider's webhook both call it). Returns the owner, the credits and whether THIS call added them.
create or replace function public.credit_order_mark_paid(p_provider_order_id text, p_payment_id text, p_amount_paise integer)
returns table (owner_user_id uuid, quantity integer, newly_paid boolean)
language plpgsql security definer set search_path = '' as $$
declare
  v_order public.credit_orders%rowtype;
begin
  select * into v_order from public.credit_orders o where o.provider = 'razorpay' and o.provider_order_id = p_provider_order_id for update;
  if not found then
    raise exception 'order_not_found' using errcode = 'CR002';
  end if;
  if p_amount_paise is not null and p_amount_paise <> v_order.amount_paise then
    raise exception 'amount_mismatch' using errcode = 'CR003';
  end if;
  if v_order.status = 'paid' then
    return query select v_order.owner_user_id, v_order.quantity, false;
    return;
  end if;
  update public.credit_orders set status = 'paid', payment_id = p_payment_id, paid_at = now() where id = v_order.id;
  perform public.credits_apply(v_order.owner_user_id, v_order.quantity, 'purchase', 'order:' || p_provider_order_id, 'payment ' || p_payment_id);
  return query select v_order.owner_user_id, v_order.quantity, true;
end $$;

create or replace function public.credit_order_owner(p_provider_order_id text) returns uuid
language sql stable security definer set search_path = '' as $$
  select owner_user_id from public.credit_orders where provider = 'razorpay' and provider_order_id = p_provider_order_id
$$;

create or replace function public.credit_settings_get() returns integer
language sql stable security definer set search_path = '' as $$
  select signup_credits from public.credit_settings where id
$$;

create or replace function public.credit_settings_set(p_signup_credits integer) returns integer
language sql security definer set search_path = '' as $$
  update public.credit_settings set signup_credits = p_signup_credits, updated_at = now() where id returning signup_credits
$$;

revoke all on function public.credits_apply(uuid, integer, text, text, text),
  public.credits_refund_run(uuid), public.credits_balance(uuid), public.credits_history(uuid, integer),
  public.credit_order_create(uuid, text, integer, integer), public.credit_order_mark_paid(text, text, integer),
  public.credit_order_owner(text), public.credit_settings_get(), public.credit_settings_set(integer)
  from public, anon, authenticated, service_role;
grant execute on function public.credits_apply(uuid, integer, text, text, text),
  public.credits_refund_run(uuid), public.credits_balance(uuid), public.credits_history(uuid, integer),
  public.credit_order_create(uuid, text, integer, integer), public.credit_order_mark_paid(text, text, integer),
  public.credit_order_owner(text), public.credit_settings_get(), public.credit_settings_set(integer)
  to app_system;

-- ── every new account gets the signup grant ─────────────────────────────────────────────────────
create or replace function app_private.profiles_signup_credits() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  v_credits integer;
begin
  select signup_credits into v_credits from public.credit_settings where id;
  if coalesce(v_credits, 0) > 0 then
    perform public.credits_apply(new.user_id, v_credits, 'signup', 'signup', 'welcome credit');
  end if;
  return new;
end $$;
revoke all on function app_private.profiles_signup_credits() from public;
create trigger profiles_signup_credits after insert on public.profiles
  for each row execute function app_private.profiles_signup_credits();

-- Every account that already exists gets the same grant once (its ref is the same, so this is safe to repeat).
insert into public.credit_ledger (owner_user_id, delta, reason, ref, note)
select p.user_id, s.signup_credits, 'signup', 'signup', 'welcome credit'
  from public.profiles p cross join public.credit_settings s where s.signup_credits > 0
on conflict (owner_user_id, ref) do nothing;
