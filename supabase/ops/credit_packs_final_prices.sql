-- ONE-TIME OPERATIONS STEP (not a migration): move the LIVE project to the final report-plan prices.
--   Single  1 report : INR 19900 paise (Rs 199)    USD 199 cents  ($1.99)
--   Family  5 reports: INR 79900 paise (Rs 799)    USD 799 cents  ($7.99)
--   Care   20 reports: INR 249900 paise (Rs 2,499) USD 2499 cents ($24.99)
-- Ids, report counts and labels are unchanged. Only the six prices change. Balances and old orders are not touched.
--
-- Run as the database owner, ONLY after the owner has said "apply prices". It is one transaction:
--   1. it refuses to run unless the live packs are EXACTLY the earlier prices (so it can never overwrite a deliberate change),
--   2. it calls credit_packs_set(), and
--   3. it reads the result back and raises an error (which rolls everything back) if anything differs from the final list.
-- Undo: supabase/ops/credit_packs_final_prices.rollback.sql (puts the earlier prices back, with the same guard and read-back).

begin;

do $$
declare
  v_before constant jsonb := '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":699}},
                               {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":44900,"USD":2499}},
                               {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":149900,"USD":7999}}]'::jsonb;
  v_final  constant jsonb := '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":19900,"USD":199}},
                               {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":79900,"USD":799}},
                               {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":249900,"USD":2499}}]'::jsonb;
  v_now jsonb := public.credit_packs_get();
  v_after jsonb;
begin
  if v_now = v_final then
    raise notice 'credit packs already hold the final prices: nothing to do';
    return;
  end if;
  if v_now is distinct from v_before then
    raise exception 'refusing to change prices: the live packs are not the earlier prices (%)', v_now;
  end if;
  perform public.credit_packs_set(v_final);
  v_after := public.credit_packs_get();
  if v_after is distinct from v_final then
    raise exception 'read-back check failed: packs are now %', v_after;
  end if;
  raise notice 'credit packs now hold the final prices (read-back matched)';
end $$;

-- Read-back for the owner to see (also run it again after COMMIT):
select p ->> 'id' as pack, p ->> 'label' as label, (p ->> 'credits')::int as reports,
       (p -> 'prices' ->> 'INR')::int as inr_paise, (p -> 'prices' ->> 'USD')::int as usd_cents
from jsonb_array_elements(public.credit_packs_get()) p order by (p ->> 'credits')::int;

commit;
