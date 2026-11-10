-- New prices for the credit packs (shown to people as report plans). Changes ONLY the six prices.
--   Single  1 report : INR 9900 paise  (₹99)     USD 99 cents   ($0.99)   (was ₹199 / $1.99)
--   Family  5 reports: INR 49900 paise (₹499)    USD 599 cents  ($5.99)   (was ₹799 / $7.99)
--   Care   20 reports: INR 159900 paise (₹1,599) USD 1899 cents ($18.99)  (was ₹2,499 / $24.99)
-- Ids, reports and labels stay exactly as they are.
--
-- Same approach as 20261105000001: CONDITIONAL. The packs are updated only while they hold exactly the previous prices, so a
-- deliberate credit_packs_set() is never overwritten; the column default always moves, so a fresh database starts here.
-- The live project is moved with supabase/ops/credit_packs_prices_v3.sql (after the owner says "apply prices").
-- Rollback: supabase/rollback/20261110000001_credit_pack_prices_v3.down.sql.

update public.credit_settings set updated_at = now(), packs =
  '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":99}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":49900,"USD":599}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":159900,"USD":1899}}]'::jsonb
  where id
    and packs = '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":19900,"USD":199}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":79900,"USD":799}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":249900,"USD":2499}}]'::jsonb;

alter table public.credit_settings alter column packs set default
  '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":99}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":49900,"USD":599}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":159900,"USD":1899}}]'::jsonb;
