-- ONE-TIME OPERATIONS STEP (not a migration): move the LIVE project to the new report plans, rupees only.
--   Single  1 report : INR 9900 paise   (Rs 99)       id pack_1   (unchanged id)
--   Family  3 reports: INR 49900 paise  (Rs 499)      id pack_3   (was pack_5)
--   Care   10 reports: INR 139900 paise (Rs 1,399)    id pack_10  (was pack_20)
-- The database REQUIRES a USD price on every plan, so each has a USD figure (119 / 599 / 1699 cents). The app never shows
-- it (it sells in rupees only) and the Android app buys through Google Play, which sets its own prices. Change these three
-- numbers below if you want a different hidden USD figure, before running.
-- The Google Play product mapping moves with the ids: pack_1 -> rohini_single, pack_3 -> rohini_family, pack_10 -> rohini_care.
-- Signup grant is NOT touched (the first report stays free: credit_settings.signup_credits).
-- Balances and old orders are not touched; orders already created keep their price and their old pack id.
--
-- Run as the database owner, ONLY after the owner says "apply prices". One transaction:
--   1. it refuses to run unless the live plans are one of the three KNOWN earlier states A, B or C below (so it never overwrites a deliberate change),
--   2. it sets the plans and the Play mapping, and
--   3. it reads both back and raises an error (which rolls everything back) if anything differs.
-- Undo: supabase/ops/credit_packs_new_prices.rollback.sql.

begin;

do $$
declare
  -- earlier state A: the first seed
  v_a constant jsonb := '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":699}},
                          {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":44900,"USD":2499}},
                          {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":149900,"USD":7999}}]'::jsonb;
  -- earlier state B: the prices set on 2026-11-05
  v_b constant jsonb := '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":19900,"USD":199}},
                          {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":79900,"USD":799}},
                          {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":249900,"USD":2499}}]'::jsonb;
  -- earlier state C: what the live project actually held on 2026-11-11 (1 / 5 / 20 reports at Rs 99 / 499 / 1,599)
  v_c constant jsonb := '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":99}},
                          {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":49900,"USD":599}},
                          {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":159900,"USD":1899}}]'::jsonb;
  v_new constant jsonb := '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":119}},
                            {"id":"pack_3","credits":3,"label":"Family","prices":{"INR":49900,"USD":599}},
                            {"id":"pack_10","credits":10,"label":"Care","prices":{"INR":139900,"USD":1699}}]'::jsonb;
  v_new_play constant jsonb := '{"pack_1":"rohini_single","pack_3":"rohini_family","pack_10":"rohini_care"}'::jsonb;
  v_now jsonb := public.credit_packs_get();
begin
  if v_now = v_new and public.credit_play_products_get() = v_new_play then
    raise notice 'the new plans are already in place: nothing to do';
    return;
  end if;
  if v_now is distinct from v_a and v_now is distinct from v_b and v_now is distinct from v_c then
    raise exception 'refusing to change plans: the live plans are not a known earlier state (%)', v_now;
  end if;
  perform public.credit_packs_set(v_new);
  update public.credit_settings set play_products = v_new_play where id;
  if public.credit_packs_get() is distinct from v_new then
    raise exception 'read-back check failed: plans are now %', public.credit_packs_get();
  end if;
  if public.credit_play_products_get() is distinct from v_new_play then
    raise exception 'read-back check failed: play products are now %', public.credit_play_products_get();
  end if;
  raise notice 'new plans and Play mapping are in place (read-back matched)';
end $$;

-- Read-back for the owner to see (run it again after COMMIT):
select p ->> 'id' as pack, p ->> 'label' as label, (p ->> 'credits')::int as reports,
       (p -> 'prices' ->> 'INR')::int as inr_paise, (p -> 'prices' ->> 'USD')::int as usd_cents
from jsonb_array_elements(public.credit_packs_get()) p order by (p ->> 'credits')::int;
select public.credit_play_products_get() as play_products;
select signup_credits as free_reports_on_signup from public.credit_settings where id;

commit;
