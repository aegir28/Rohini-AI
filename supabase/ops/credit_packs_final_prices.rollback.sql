-- ROLLBACK of credit_packs_final_prices.sql: puts the EARLIER prices back
-- (Single 9900 / 699, Family 44900 / 2499, Care 149900 / 7999). Same guard and read-back, one transaction.
-- Run only if the owner asks. Orders already created keep the price they were created with.

begin;

do $$
declare
  v_earlier constant jsonb := '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":699}},
                                {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":44900,"USD":2499}},
                                {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":149900,"USD":7999}}]'::jsonb;
  v_final   constant jsonb := '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":19900,"USD":199}},
                                {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":79900,"USD":799}},
                                {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":249900,"USD":2499}}]'::jsonb;
  v_now jsonb := public.credit_packs_get();
begin
  if v_now = v_earlier then
    raise notice 'credit packs already hold the earlier prices: nothing to do';
    return;
  end if;
  if v_now is distinct from v_final then
    raise exception 'refusing to roll back: the live packs are not the final prices (%)', v_now;
  end if;
  perform public.credit_packs_set(v_earlier);
  if public.credit_packs_get() is distinct from v_earlier then
    raise exception 'read-back check failed after rollback';
  end if;
end $$;

select p ->> 'id' as pack, (p -> 'prices' ->> 'INR')::int as inr_paise, (p -> 'prices' ->> 'USD')::int as usd_cents
from jsonb_array_elements(public.credit_packs_get()) p order by (p ->> 'credits')::int;

commit;
