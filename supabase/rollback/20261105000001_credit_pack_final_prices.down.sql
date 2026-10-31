-- Reverses 20261105000001_credit_pack_final_prices.sql: puts the earlier prices (the seed of 20261104000001) back, but only
-- while the packs still hold exactly the final prices (it never touches prices set to anything else), and restores the
-- column default. Ids, reports and labels are unchanged either way.
update public.credit_settings set updated_at = now(), packs =
  '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":699}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":44900,"USD":2499}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":149900,"USD":7999}}]'::jsonb
  where id
    and packs = '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":19900,"USD":199}},
                  {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":79900,"USD":799}},
                  {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":249900,"USD":2499}}]'::jsonb;

alter table public.credit_settings alter column packs set default
  '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":699}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":44900,"USD":2499}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":149900,"USD":7999}}]'::jsonb;
