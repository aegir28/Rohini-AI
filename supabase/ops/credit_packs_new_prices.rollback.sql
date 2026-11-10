-- Undo credit_packs_new_prices.sql: puts back the plans the live project held before it (Single 1 / Family 5 / Care 20, Rs 99 / 499 / 1,599) and the
-- earlier Play mapping. Same guard and read-back. Run as the database owner. Balances and orders are not touched.
begin;

do $$
declare
  v_new constant jsonb := '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":119}},
                            {"id":"pack_3","credits":3,"label":"Family","prices":{"INR":49900,"USD":599}},
                            {"id":"pack_10","credits":10,"label":"Care","prices":{"INR":139900,"USD":1699}}]'::jsonb;
  v_old constant jsonb := '[{"id":"pack_1","credits":1,"label":"Single","prices":{"INR":9900,"USD":99}},
                            {"id":"pack_5","credits":5,"label":"Family","prices":{"INR":49900,"USD":599}},
                            {"id":"pack_20","credits":20,"label":"Care","prices":{"INR":159900,"USD":1899}}]'::jsonb;
  v_old_play constant jsonb := '{"pack_1":"rohini_single","pack_5":"rohini_family","pack_20":"rohini_care"}'::jsonb;
begin
  if public.credit_packs_get() = v_old then
    raise notice 'the earlier plans are already in place: nothing to do';
    return;
  end if;
  if public.credit_packs_get() is distinct from v_new then
    raise exception 'refusing to roll back: the live plans are not the new plans (%)', public.credit_packs_get();
  end if;
  perform public.credit_packs_set(v_old);
  update public.credit_settings set play_products = v_old_play where id;
  if public.credit_packs_get() is distinct from v_old or public.credit_play_products_get() is distinct from v_old_play then
    raise exception 'read-back check failed after the rollback';
  end if;
  raise notice 'earlier plans and Play mapping are back (read-back matched)';
end $$;

select p ->> 'id' as pack, p ->> 'label' as label, (p ->> 'credits')::int as reports, (p -> 'prices' ->> 'INR')::int as inr_paise
from jsonb_array_elements(public.credit_packs_get()) p order by (p ->> 'credits')::int;
select public.credit_play_products_get() as play_products;

commit;
