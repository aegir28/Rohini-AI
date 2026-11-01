-- Razorpay hardening: credit packs read from the database, an audit trail of payment notices, refunds, and a ledger that
-- may go into debt after a refund.
--   * credit_settings.packs: the packs on sale ({id, credits, price_paise, label}); validated by a CHECK. Placeholder prices.
--   * credit_orders.pack_id: which pack an order was for (nullable; old orders have none).
--   * credit_payment_events: one row per Razorpay notice (unique event id) - an audit trail, never personal data.
--   * credit_refunds: one row per Razorpay refund (unique refund id) so a refund is applied once, even partly.
--   * credit_order_refund(): removes the credits a refund pays back, as a ledger row with reason 'refund'. It may take the
--     balance below zero (a debt); the next purchase pays the debt first because the balance is the sum of the rows.
--   * credits_apply(): REPLACED (same signature). The old body refused any row that left the balance below zero, which
--     would also have refused a purchase made while in debt. Now only a SPEND (negative delta) is refused. Rollback restores
--     the old body.
-- Everything else is additive. Rollback: supabase/rollback/20261103000001_razorpay_credit_packs_and_refunds.down.sql.

-- ── packs ───────────────────────────────────────────────────────────────────────────────────────
create or replace function app_private.credit_packs_valid(p jsonb) returns boolean
language sql immutable set search_path = '' as $$
  select coalesce(
    jsonb_typeof(p) = 'array'
    and jsonb_array_length(p) between 1 and 10
    and not exists (
      select 1 from jsonb_array_elements(p) e
      where not coalesce(
        jsonb_typeof(e) = 'object'
        and e ?& array['id', 'credits', 'price_paise', 'label']
        and jsonb_typeof(e -> 'id') = 'string'          and (e ->> 'id') ~ '^[a-z0-9_]{1,30}$'
        and jsonb_typeof(e -> 'credits') = 'number'     and (e ->> 'credits') ~ '^([1-9][0-9]?|100)$'
        and jsonb_typeof(e -> 'price_paise') = 'number' and (e ->> 'price_paise') ~ '^([1-9][0-9]{2,6}|10000000)$'
        and jsonb_typeof(e -> 'label') = 'string'       and char_length(e ->> 'label') between 1 and 40,
        false)
    )
    and (select count(distinct e ->> 'id') from jsonb_array_elements(p) e) = jsonb_array_length(p),
    false)
$$;

alter table public.credit_settings add column packs jsonb not null default
  '[{"id":"pack_1","credits":1,"price_paise":5000,"label":"1 credit"},
    {"id":"pack_5","credits":5,"price_paise":22500,"label":"5 credits"},
    {"id":"pack_20","credits":20,"price_paise":80000,"label":"20 credits"}]'::jsonb;
alter table public.credit_settings add constraint credit_settings_packs_valid
  check (app_private.credit_packs_valid(packs));

alter table public.credit_orders add column pack_id text check (pack_id is null or char_length(pack_id) between 1 and 30);

create or replace function public.credit_packs_get() returns jsonb
language sql stable security definer set search_path = '' as $$
  select packs from public.credit_settings where id
$$;

create or replace function public.credit_packs_set(p_packs jsonb) returns jsonb
language sql security definer set search_path = '' as $$
  update public.credit_settings set packs = p_packs, updated_at = now() where id returning packs
$$;

create or replace function public.credit_order_create_pack(
  p_owner uuid, p_provider_order_id text, p_pack_id text, p_quantity integer, p_amount_paise integer
) returns uuid
language sql security definer set search_path = '' as $$
  insert into public.credit_orders (owner_user_id, provider_order_id, pack_id, quantity, amount_paise)
  values (p_owner, p_provider_order_id, p_pack_id, p_quantity, p_amount_paise) returning id
$$;

-- ── payment notices (audit trail) ───────────────────────────────────────────────────────────────
create table public.credit_payment_events (
  id                uuid primary key default gen_random_uuid(),
  provider          text not null default 'razorpay' check (provider in ('razorpay')),
  event_id          text not null check (char_length(event_id) between 1 and 200),
  event_type        text not null check (char_length(event_type) between 1 and 80),
  provider_order_id text check (provider_order_id is null or char_length(provider_order_id) <= 200),
  payment_id        text check (payment_id is null or char_length(payment_id) <= 200),
  created_at        timestamptz not null default now(),
  constraint credit_payment_events_event_key unique (provider, event_id)
);
alter table public.credit_payment_events enable row level security;
alter table public.credit_payment_events force row level security;
revoke all on public.credit_payment_events from public, anon, authenticated, service_role;

-- True when the notice is new, false when it was already recorded. Crediting never depends on this (it is idempotent by
-- itself), so a notice whose processing crashed is still processed when Razorpay retries it.
create or replace function public.credit_event_record(
  p_event_id text, p_event_type text, p_provider_order_id text, p_payment_id text
) returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.credit_payment_events (event_id, event_type, provider_order_id, payment_id)
  values (p_event_id, p_event_type, p_provider_order_id, p_payment_id)
  on conflict (provider, event_id) do nothing;
  return found;
end $$;

-- ── refunds ─────────────────────────────────────────────────────────────────────────────────────
create table public.credit_refunds (
  id                 uuid primary key default gen_random_uuid(),
  order_id           uuid not null references public.credit_orders (id) on delete cascade,
  provider_refund_id text not null check (char_length(provider_refund_id) between 1 and 200),
  amount_paise       integer not null check (amount_paise > 0),
  credits_removed    integer not null check (credits_removed >= 0),
  created_at         timestamptz not null default now(),
  constraint credit_refunds_refund_key unique (provider_refund_id)
);
create index credit_refunds_order_idx on public.credit_refunds (order_id);
alter table public.credit_refunds enable row level security;
alter table public.credit_refunds force row level security;
revoke all on public.credit_refunds from public, anon, authenticated, service_role;

-- Applies one Razorpay refund, once per refund id. Credits removed = floor(order credits x refunded share), counted over all
-- the order's refunds so partial refunds add up and never exceed the order. The ledger row may leave a negative balance.
create or replace function public.credit_order_refund(p_provider_order_id text, p_refund_id text, p_amount_paise integer)
returns table (o_owner uuid, o_removed integer, o_new boolean)
language plpgsql security definer set search_path = '' as $$
declare
  v_order public.credit_orders%rowtype;
  v_prev_paise integer;
  v_prev_credits integer;
  v_total integer;
  v_remove integer;
begin
  select * into v_order from public.credit_orders o where o.provider = 'razorpay' and o.provider_order_id = p_provider_order_id for update;
  if not found then
    raise exception 'order_not_found' using errcode = 'CR002';
  end if;
  if v_order.status <> 'paid' then
    raise exception 'order_not_paid' using errcode = 'CR004';
  end if;
  if exists (select 1 from public.credit_refunds r where r.provider_refund_id = p_refund_id) then
    return query select v_order.owner_user_id, 0, false;
    return;
  end if;
  select coalesce(sum(r.amount_paise), 0)::integer, coalesce(sum(r.credits_removed), 0)::integer
    into v_prev_paise, v_prev_credits from public.credit_refunds r where r.order_id = v_order.id;
  v_total := least(v_prev_paise + p_amount_paise, v_order.amount_paise);
  v_remove := greatest((v_order.quantity::bigint * v_total / v_order.amount_paise)::integer - v_prev_credits, 0);
  insert into public.credit_refunds (order_id, provider_refund_id, amount_paise, credits_removed)
  values (v_order.id, p_refund_id, p_amount_paise, v_remove);
  if v_remove > 0 then
    perform pg_advisory_xact_lock(hashtextextended('credits:' || v_order.owner_user_id::text, 0));
    insert into public.credit_ledger (owner_user_id, delta, reason, ref, note)
    values (v_order.owner_user_id, -v_remove, 'refund', 'payment_refund:' || p_refund_id, 'payment refunded')
    on conflict (owner_user_id, ref) do nothing;
  end if;
  return query select v_order.owner_user_id, v_remove, true;
end $$;

-- ── the ledger may be in debt after a refund; only a spend is refused ──────────────────────────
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
  if p_delta < 0 and v_balance + p_delta < 0 then
    raise exception 'insufficient_credits' using errcode = 'CR001';
  end if;
  insert into public.credit_ledger (owner_user_id, delta, reason, ref, note) values (p_owner, p_delta, p_reason, p_ref, p_note);
  return v_balance + p_delta;
end $$;

-- ── who may run what ────────────────────────────────────────────────────────────────────────────
revoke all on function public.credit_packs_get(), public.credit_packs_set(jsonb),
  public.credit_order_create_pack(uuid, text, text, integer, integer),
  public.credit_event_record(text, text, text, text),
  public.credit_order_refund(text, text, integer)
  from public, anon, authenticated, service_role;
grant execute on function public.credit_packs_get(), public.credit_packs_set(jsonb),
  public.credit_order_create_pack(uuid, text, text, integer, integer),
  public.credit_event_record(text, text, text, text),
  public.credit_order_refund(text, text, integer)
  to app_system;
