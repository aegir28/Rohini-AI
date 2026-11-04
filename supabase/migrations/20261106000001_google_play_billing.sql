-- Google Play Billing (Android): purchases and voided purchases from Google Play, through the same credit ledger.
-- Builds on 20261030000001 (credits), 20261103000001 (refunds, notices) and 20261104000001 (currencies); none is edited.
-- ADDITIVE: no existing function is replaced. What is new:
--   * credit_settings.play_products: which Play product id sells which pack ({"pack_1": "rohini_single", ...}). The ONE
--     place the mapping lives; validated by a CHECK. The pack list, its prices and the Razorpay functions are untouched.
--   * credit_orders.provider and credit_payment_events.provider: the CHECKs now also allow 'google_play' (the old
--     single-value CHECKs are replaced by wider ones; no data changes).
--   * a unique index so one purchase token (stored only as a SHA-256 hash, never the token) credits one order.
--   * credit_play_purchase_apply(): records a Google order for a known pack and adds its reports once (idempotent per
--     Google order id and per token); refuses an order that belongs to another account (CR007) or an unknown product (CR005).
--   * credit_play_purchase_void(): takes the reports back for a voided/refunded Google purchase, once per void id, with the
--     same proportional, cumulative maths as the Razorpay refunds (the ledger may go into debt; spends are blocked until a
--     purchase pays it).
--   * credit_play_event_record(): one audit row per Google notice (ids only, never personal data).
-- The amount stored on a Google order is the pack's nominal INR price from the pack list (Google sets the real price in
-- Play Console per country; it is used only to share a refund proportionally).
-- Rollback: supabase/rollback/20261106000001_google_play_billing.down.sql (refuses to run if any google_play order exists).

-- ── which product sells which pack ──────────────────────────────────────────────────────────────
create or replace function app_private.credit_play_products_valid(p jsonb) returns boolean
language sql immutable set search_path = '' as $$
  select coalesce(
    case when jsonb_typeof(p) = 'object' then
      (select count(*) from jsonb_object_keys(p)) between 1 and 10
      and not exists (
        select 1 from jsonb_each(p) kv
        where not coalesce(
          kv.key ~ '^[a-z0-9_]{1,30}$'
          and jsonb_typeof(kv.value) = 'string'
          and (kv.value #>> '{}') ~ '^[a-z0-9_]{3,60}$',
          false)
      )
      and (select count(distinct kv.value) from jsonb_each(p) kv) = (select count(*) from jsonb_object_keys(p))
    else false end,
    false)
$$;

alter table public.credit_settings add column play_products jsonb not null default
  '{"pack_1":"rohini_single","pack_5":"rohini_family","pack_20":"rohini_care"}'::jsonb;
alter table public.credit_settings add constraint credit_settings_play_products_valid
  check (app_private.credit_play_products_valid(play_products));

create or replace function public.credit_play_products_get() returns jsonb
language sql stable security definer set search_path = '' as $$
  select play_products from public.credit_settings where id
$$;

-- ── orders and notices may come from Google Play ────────────────────────────────────────────────
alter table public.credit_orders drop constraint if exists credit_orders_provider_check;
alter table public.credit_orders add constraint credit_orders_provider_check check (provider in ('razorpay', 'google_play'));
alter table public.credit_payment_events drop constraint if exists credit_payment_events_provider_check;
alter table public.credit_payment_events add constraint credit_payment_events_provider_check
  check (provider in ('razorpay', 'google_play'));

-- one purchase token (hash) credits one Google order, ever
create unique index credit_orders_play_token_key on public.credit_orders (payment_id) where provider = 'google_play';

-- ── a purchase ──────────────────────────────────────────────────────────────────────────────────
create or replace function public.credit_play_purchase_apply(
  p_owner uuid, p_order_id text, p_token_hash text, p_pack_id text, p_product_id text
) returns table (o_owner uuid, o_quantity integer, o_new boolean)
language plpgsql security definer set search_path = '' as $$
declare
  v_pack jsonb;
  v_mapped text;
  v_order public.credit_orders%rowtype;
begin
  select e, s.play_products ->> p_pack_id into v_pack, v_mapped
    from public.credit_settings s, jsonb_array_elements(s.packs) e
    where s.id and e ->> 'id' = p_pack_id;
  if v_pack is null or v_mapped is distinct from p_product_id then
    raise exception 'pack_unknown' using errcode = 'CR005';
  end if;
  insert into public.credit_orders
    (owner_user_id, provider, provider_order_id, pack_id, currency, quantity, amount_paise, status, payment_id, paid_at)
  values
    (p_owner, 'google_play', p_order_id, p_pack_id, 'INR', (v_pack ->> 'credits')::integer,
     (v_pack -> 'prices' ->> 'INR')::integer, 'paid', p_token_hash, now())
  on conflict (provider, provider_order_id) do nothing;
  select * into v_order from public.credit_orders o
    where o.provider = 'google_play' and o.provider_order_id = p_order_id for update;
  if v_order.owner_user_id <> p_owner or v_order.payment_id is distinct from p_token_hash then
    raise exception 'order_owner_mismatch' using errcode = 'CR007';
  end if;
  -- idempotent by ref: a replay finds the row and changes nothing
  if exists (select 1 from public.credit_ledger l where l.owner_user_id = p_owner and l.ref = 'play:' || p_order_id) then
    return query select p_owner, v_order.quantity, false;
    return;
  end if;
  perform public.credits_apply(p_owner, v_order.quantity, 'purchase', 'play:' || p_order_id, 'google play purchase');
  return query select p_owner, v_order.quantity, true;
end $$;

-- ── a voided purchase ───────────────────────────────────────────────────────────────────────────
-- p_amount_paise null = the whole order (Google voids a one-quantity purchase entirely). Credits taken back = floor(order
-- credits x refunded share) counted over all voids of the order, so repeats add up and never exceed the order.
create or replace function public.credit_play_purchase_void(p_order_id text, p_void_id text, p_amount_paise integer default null)
returns table (o_owner uuid, o_removed integer, o_new boolean)
language plpgsql security definer set search_path = '' as $$
declare
  v_order public.credit_orders%rowtype;
  v_amount integer;
  v_prev_paise integer;
  v_prev_credits integer;
  v_total integer;
  v_remove integer;
begin
  select * into v_order from public.credit_orders o
    where o.provider = 'google_play' and o.provider_order_id = p_order_id for update;
  if not found then
    raise exception 'order_not_found' using errcode = 'CR002';
  end if;
  if v_order.status <> 'paid' then
    raise exception 'order_not_paid' using errcode = 'CR004';
  end if;
  if exists (select 1 from public.credit_refunds r where r.provider_refund_id = p_void_id) then
    return query select v_order.owner_user_id, 0, false;
    return;
  end if;
  v_amount := coalesce(p_amount_paise, v_order.amount_paise);
  select coalesce(sum(r.amount_paise), 0)::integer, coalesce(sum(r.credits_removed), 0)::integer
    into v_prev_paise, v_prev_credits from public.credit_refunds r where r.order_id = v_order.id;
  v_total := least(v_prev_paise + v_amount, v_order.amount_paise);
  v_remove := greatest((v_order.quantity::bigint * v_total / v_order.amount_paise)::integer - v_prev_credits, 0);
  insert into public.credit_refunds (order_id, provider_refund_id, amount_paise, credits_removed)
  values (v_order.id, p_void_id, v_amount, v_remove);
  if v_remove > 0 then
    perform pg_advisory_xact_lock(hashtextextended('credits:' || v_order.owner_user_id::text, 0));
    insert into public.credit_ledger (owner_user_id, delta, reason, ref, note)
    values (v_order.owner_user_id, -v_remove, 'refund', 'payment_refund:' || p_void_id, 'google play purchase voided')
    on conflict (owner_user_id, ref) do nothing;
  end if;
  return query select v_order.owner_user_id, v_remove, true;
end $$;

-- ── notices (audit trail) ───────────────────────────────────────────────────────────────────────
create or replace function public.credit_play_event_record(
  p_event_id text, p_event_type text, p_order_id text, p_token_hash text
) returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.credit_payment_events (provider, event_id, event_type, provider_order_id, payment_id)
  values ('google_play', p_event_id, p_event_type, p_order_id, p_token_hash)
  on conflict (provider, event_id) do nothing;
  return found;
end $$;

-- ── who may run what: only the backend's system role ───────────────────────────────────────────
revoke all on function app_private.credit_play_products_valid(jsonb) from public;
revoke all on function public.credit_play_products_get(),
  public.credit_play_purchase_apply(uuid, text, text, text, text),
  public.credit_play_purchase_void(text, text, integer),
  public.credit_play_event_record(text, text, text, text)
  from public, anon, authenticated, service_role;
grant execute on function public.credit_play_products_get(),
  public.credit_play_purchase_apply(uuid, text, text, text, text),
  public.credit_play_purchase_void(text, text, integer),
  public.credit_play_event_record(text, text, text, text)
  to app_system;
