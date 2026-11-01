-- Credit packs in two currencies (INR paise, USD cents) with the final prices, and currency-checked order functions.
-- Builds on 20261103000001 (packs, refunds, events); that file is not edited.
--   * app_private.credit_packs_valid(): REPLACED (same signature). A pack is now {id, credits, label, prices: {INR, USD}}
--     with strict ranges (INR 100 to 10,000,000 paise; USD 50 to 1,000,000 cents). The CHECK on credit_settings.packs
--     keeps pointing at this function, so it validates the new shape from now on.
--   * credit_settings.packs: set to the six final prices (Single / Family / Care, 1 / 5 / 20 reports) and the column
--     default follows. Nothing is converted between currencies: each price is its own fixed number.
--   * credit_orders.currency: the CHECK that allowed only INR now allows INR and USD (nothing is dropped; the column,
--     its data and `amount_paise`, which holds the amount in the order's minor unit, stay).
--   * credit_order_create_priced(): creates an order only if the pack, credits and price match the packs on sale.
--   * credit_order_mark_paid_checked() / credit_order_refund_checked(): refuse a payment or refund in another currency than
--     the order's (CR006), then run the existing functions, so amount rules, once-only credit and refund maths are unchanged.
-- Additive in effect; the only things replaced are the validator body and one CHECK. Rollback:
-- supabase/rollback/20261104000001_credit_pack_currencies.down.sql (refuses to run if any USD order exists).

-- ── the pack shape ──────────────────────────────────────────────────────────────────────────────
create or replace function app_private.credit_packs_valid(p jsonb) returns boolean
language sql immutable set search_path = '' as $$
  select coalesce(
    case when jsonb_typeof(p) = 'array' then
      jsonb_array_length(p) between 1 and 10
      and not exists (
        select 1 from jsonb_array_elements(p) e
        where not coalesce(
          jsonb_typeof(e) = 'object'
          and e ?& array['id', 'credits', 'label', 'prices']
          and jsonb_typeof(e -> 'id') = 'string'      and (e ->> 'id') ~ '^[a-z0-9_]{1,30}$'
          and jsonb_typeof(e -> 'credits') = 'number' and (e ->> 'credits') ~ '^([1-9][0-9]?|100)$'
          and jsonb_typeof(e -> 'label') = 'string'   and char_length(e ->> 'label') between 1 and 40
          and jsonb_typeof(e -> 'prices') = 'object'
          and (e -> 'prices') ?& array['INR', 'USD']
          and case when jsonb_typeof(e -> 'prices') = 'object'
                   then (select count(*) from jsonb_object_keys(e -> 'prices')) = 2 else false end
          and jsonb_typeof(e -> 'prices' -> 'INR') = 'number'
          and (e -> 'prices' ->> 'INR') ~ '^([1-9][0-9]{2,6}|10000000)$'
          and jsonb_typeof(e -> 'prices' -> 'USD') = 'number'
          and (e -> 'prices' ->> 'USD') ~ '^(5[0-9]|[6-9][0-9]|[1-9][0-9]{2,5}|1000000)$',
          false)
      )
      and (select count(distinct e ->> 'id') from jsonb_array_elements(p) e) = jsonb_array_length(p)
    else false end,
    false)
$$;

-- ── the final prices ────────────────────────────────────────────────────────────────────────────
update public.credit_settings set updated_at = now(), packs =
  '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":699}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":44900,"USD":2499}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":149900,"USD":7999}}]'::jsonb
  where id;

alter table public.credit_settings alter column packs set default
  '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":699}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":44900,"USD":2499}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":149900,"USD":7999}}]'::jsonb;

-- ── orders may be in USD ────────────────────────────────────────────────────────────────────────
alter table public.credit_orders drop constraint if exists credit_orders_currency_check;
alter table public.credit_orders add constraint credit_orders_currency_check check (currency in ('INR', 'USD'));

-- Creates an order only for a pack on sale, with exactly its credits and its price in that currency (so an order can never be
-- cheaper than the packs say, even if the caller is wrong). CR005 when they do not match.
create or replace function public.credit_order_create_priced(
  p_owner uuid, p_provider_order_id text, p_pack_id text, p_currency text, p_quantity integer, p_amount_minor integer
) returns uuid
language plpgsql security definer set search_path = '' as $$
declare
  v_pack jsonb;
  v_id uuid;
begin
  select e into v_pack from public.credit_settings s, jsonb_array_elements(s.packs) e
    where s.id and e ->> 'id' = p_pack_id;
  if v_pack is null
     or (v_pack ->> 'credits')::integer <> p_quantity
     or (v_pack -> 'prices' ->> p_currency)::integer is distinct from p_amount_minor then
    raise exception 'pack_price_mismatch' using errcode = 'CR005';
  end if;
  insert into public.credit_orders (owner_user_id, provider_order_id, pack_id, currency, quantity, amount_paise)
  values (p_owner, p_provider_order_id, p_pack_id, p_currency, p_quantity, p_amount_minor) returning id into v_id;
  return v_id;
end $$;

-- A payment in another currency than the order's adds nothing (CR006); otherwise exactly credit_order_mark_paid().
create or replace function public.credit_order_mark_paid_checked(
  p_provider_order_id text, p_payment_id text, p_amount_minor integer, p_currency text
) returns table (owner_user_id uuid, quantity integer, newly_paid boolean)
language plpgsql security definer set search_path = '' as $$
declare
  v_currency text;
begin
  select o.currency into v_currency from public.credit_orders o
    where o.provider = 'razorpay' and o.provider_order_id = p_provider_order_id;
  if not found then
    raise exception 'order_not_found' using errcode = 'CR002';
  end if;
  if p_currency is distinct from v_currency then
    raise exception 'currency_mismatch' using errcode = 'CR006';
  end if;
  return query select * from public.credit_order_mark_paid(p_provider_order_id, p_payment_id, p_amount_minor);
end $$;

-- A refund in another currency than the order's takes nothing back (CR006); otherwise exactly credit_order_refund().
create or replace function public.credit_order_refund_checked(
  p_provider_order_id text, p_refund_id text, p_amount_minor integer, p_currency text
) returns table (o_owner uuid, o_removed integer, o_new boolean)
language plpgsql security definer set search_path = '' as $$
declare
  v_currency text;
begin
  select o.currency into v_currency from public.credit_orders o
    where o.provider = 'razorpay' and o.provider_order_id = p_provider_order_id;
  if not found then
    raise exception 'order_not_found' using errcode = 'CR002';
  end if;
  if p_currency is distinct from v_currency then
    raise exception 'currency_mismatch' using errcode = 'CR006';
  end if;
  return query select * from public.credit_order_refund(p_provider_order_id, p_refund_id, p_amount_minor);
end $$;

revoke all on function public.credit_order_create_priced(uuid, text, text, text, integer, integer),
  public.credit_order_mark_paid_checked(text, text, integer, text),
  public.credit_order_refund_checked(text, text, integer, text)
  from public, anon, authenticated, service_role;
grant execute on function public.credit_order_create_priced(uuid, text, text, text, integer, integer),
  public.credit_order_mark_paid_checked(text, text, integer, text),
  public.credit_order_refund_checked(text, text, integer, text)
  to app_system;
