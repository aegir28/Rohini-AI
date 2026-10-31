-- The final global prices for the credit packs (shown to people as report plans). Changes ONLY the six prices.
--   Single  1 report : INR 19900 paise (₹199)   USD 199 cents  ($1.99)
--   Family  5 reports: INR 79900 paise (₹799)   USD 799 cents  ($7.99)
--   Care   20 reports: INR 249900 paise (₹2,499) USD 2499 cents ($24.99)
-- Ids, reports and labels stay exactly as they are.
--
-- Why a migration at all: 20261104000001 (already applied; not edited) seeds the earlier prices, so a database built from
-- the migrations (CI, a new environment) would start with them. This moves a fresh database to the final prices.
-- It is CONDITIONAL: the packs are updated only while they still hold exactly that earlier seed, so it never overwrites
-- prices set deliberately with credit_packs_set(). On a database where credit_packs_set() was already run with the final
-- prices it changes no price and only moves the column default. Either order ends with the same prices.
-- Rollback: supabase/rollback/20261105000001_credit_pack_final_prices.down.sql.

update public.credit_settings set updated_at = now(), packs =
  '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":19900,"USD":199}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":79900,"USD":799}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":249900,"USD":2499}}]'::jsonb
  where id
    and packs = '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":699}},
                  {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":44900,"USD":2499}},
                  {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":149900,"USD":7999}}]'::jsonb;

alter table public.credit_settings alter column packs set default
  '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":19900,"USD":199}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":79900,"USD":799}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":249900,"USD":2499}}]'::jsonb;
