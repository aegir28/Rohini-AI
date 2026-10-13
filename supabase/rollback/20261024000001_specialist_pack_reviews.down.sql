-- Reverses 20261024000001_specialist_pack_reviews.sql.
delete from public.registry_reviews where registry = 'specialist_packs';
alter table public.registry_reviews drop constraint registry_reviews_registry_check;
alter table public.registry_reviews add constraint registry_reviews_registry_check
  check (registry in ('medicines', 'lab_ranges', 'red_flags', 'case_types', 'conditions'));
