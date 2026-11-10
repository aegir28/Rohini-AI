-- New INR prices for the credit packs (shown to people as report plans). Changes ONLY the three INR prices.
--   Single  1 report : INR 9900 paise  (₹99)     (was ₹199)   USD unchanged, 199 cents ($1.99)
--   Family  5 reports: INR 49900 paise (₹499)    (was ₹799)   USD unchanged, 799 cents ($7.99)
--   Care   20 reports: INR 159900 paise (₹1,599) (was ₹2,499) USD unchanged, 2499 cents ($24.99)
-- Ids, reports, labels and the USD prices stay exactly as they are.
--
-- Same approach as 20261105000001: CONDITIONAL. The packs are updated only while they hold exactly the previous prices, so a
-- deliberate credit_packs_set() is never overwritten; the column default always moves, so a fresh database starts here.
-- The live project is moved with supabase/ops/credit_packs_prices_v3.sql (after the owner says "apply prices").
-- Rollback: supabase/rollback/20261110000001_credit_pack_prices_v3.down.sql.

update public.credit_settings set updated_at = now(), packs =
  '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":199}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":49900,"USD":799}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":159900,"USD":2499}}]'::jsonb
  where id
    and packs = '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":19900,"USD":199}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":79900,"USD":799}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":249900,"USD":2499}}]'::jsonb;

alter table public.credit_settings alter column packs set default
  '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":199}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":49900,"USD":799}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":159900,"USD":2499}}]'::jsonb;
