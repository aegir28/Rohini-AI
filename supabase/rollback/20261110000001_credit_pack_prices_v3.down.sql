-- Reverses 20261110000001_credit_pack_prices_v3.sql: puts the previous INR prices (₹199 / ₹799 / ₹2,499) back, only while the
-- packs still hold exactly the v3 prices, and restores the column default.
update public.credit_settings set updated_at = now(), packs =
  '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":19900,"USD":199}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":79900,"USD":799}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":249900,"USD":2499}}]'::jsonb
  where id
    and packs = '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":199}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":49900,"USD":799}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":159900,"USD":2499}}]'::jsonb;

alter table public.credit_settings alter column packs set default
  '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":19900,"USD":199}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":79900,"USD":799}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":249900,"USD":2499}}]'::jsonb;
