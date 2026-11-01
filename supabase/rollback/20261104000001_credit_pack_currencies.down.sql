-- Reverses 20261104000001_credit_pack_currencies.sql (back to the state after 20261103000001).
-- Refuses to run if any USD order exists: those orders cannot be represented by the old INR-only constraint, and nothing
-- is deleted to make room for it. The packs go back to the old shape using their INR price (USD prices are dropped from the
-- settings row only; they are in the migration file).
do $$
begin
  if exists (select 1 from public.credit_orders where currency <> 'INR') then
    raise exception 'rollback refused: USD orders exist (nothing was changed)';
  end if;
end $$;

drop function if exists public.credit_order_refund_checked(text, text, integer, text);
drop function if exists public.credit_order_mark_paid_checked(text, text, integer, text);
drop function if exists public.credit_order_create_priced(uuid, text, text, text, integer, integer);

alter table public.credit_orders drop constraint if exists credit_orders_currency_check;
alter table public.credit_orders add constraint credit_orders_currency_check check (currency = 'INR');

-- the validator of 20261103000001 (price_paise per pack), then the packs in that shape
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

update public.credit_settings s set updated_at = now(), packs = (
  select jsonb_agg(jsonb_build_object('id', t.e ->> 'id', 'credits', (t.e ->> 'credits')::integer,
                                      'price_paise', (t.e -> 'prices' ->> 'INR')::integer, 'label', t.e ->> 'label')
                   order by t.n)
  from jsonb_array_elements(s.packs) with ordinality as t(e, n))
  where s.id;

alter table public.credit_settings alter column packs set default
  '[{"id":"pack_1","credits":1,"price_paise":5000,"label":"1 credit"},
    {"id":"pack_5","credits":5,"price_paise":22500,"label":"5 credits"},
    {"id":"pack_20","credits":20,"price_paise":80000,"label":"20 credits"}]'::jsonb;
