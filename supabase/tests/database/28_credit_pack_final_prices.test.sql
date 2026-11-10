-- The final prices (migration 20261105000001): a fresh database holds them, the migration's UPDATE is conditional (it never
-- overwrites prices set on purpose), only the six prices differ from the earlier seed, and the column default matches.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

do $$ begin execute format('grant app_system, app_backend to %I', current_user); end $$;

-- ── a database built from the migrations holds the final prices ─────────────────────────────────────────────────────────
select is(public.credit_packs_get(),
  '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":199}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":49900,"USD":799}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":159900,"USD":2499}}]'::jsonb,
  'Single 9900 / 199, Family 49900 / 799, Care 159900 / 2499 (paise / cents; migration 20261110000001), same ids, reports and labels');
select is((select (pg_get_expr(d.adbin, d.adrelid)) like '%159900%' and (pg_get_expr(d.adbin, d.adrelid)) not like '%149900%'
             from pg_attrdef d join pg_attribute a on a.attrelid = d.adrelid and a.attnum = d.adnum
            where d.adrelid = 'public.credit_settings'::regclass and a.attname = 'packs'), true, 'the column default is the final prices');

-- ── only the prices differ from the earlier seed ────────────────────────────────────────────────────────────────────────
select is(
  (select jsonb_agg((e - 'prices') order by e ->> 'id') from jsonb_array_elements(public.credit_packs_get()) e),
  '[{"id":"pack_1","credits":1,"label":"Single"},{"id":"pack_20","credits":20,"label":"Care"},{"id":"pack_5","credits":5,"label":"Family"}]'::jsonb,
  'ids, reports and labels are exactly as before');

-- ── the migration's UPDATE is conditional ───────────────────────────────────────────────────────────────────────────────
-- (the same statement as the migration, run against prices set on purpose: it must change nothing)
select public.credit_packs_set('[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":12300,"USD":123}},
                                 {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":45600,"USD":456}},
                                 {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":78900,"USD":789}}]'::jsonb);
update public.credit_settings set updated_at = now(), packs =
  '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":19900,"USD":199}},
    {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":79900,"USD":799}},
    {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":249900,"USD":2499}}]'::jsonb
  where id
    and packs = '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":699}},
                  {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":44900,"USD":2499}},
                  {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":149900,"USD":7999}}]'::jsonb;
select is((public.credit_packs_get() -> 0 -> 'prices' ->> 'INR')::int, 12300, 'prices set on purpose are not overwritten');

-- ── and credit_packs_set() reaches the final prices in one step, changing only the prices ───────────────────────────────
select public.credit_packs_set('[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":19900,"USD":199}},
                                 {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":79900,"USD":799}},
                                 {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":249900,"USD":2499}}]'::jsonb);
select is((select string_agg((e ->> 'id') || ':' || (e ->> 'credits') || ':' || (e ->> 'label') || ':' || (e -> 'prices' ->> 'INR') || ':' || (e -> 'prices' ->> 'USD'), ',' order by (e ->> 'credits')::int)
             from jsonb_array_elements(public.credit_packs_get()) e),
          'pack_1:1:Single:19900:199,pack_5:5:Family:79900:799,pack_20:20:Care:249900:2499', 'the final prices read back');

select * from finish();
rollback;
