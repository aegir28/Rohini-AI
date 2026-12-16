-- Reverses 20261207000001_must_not_miss_reviews.sql.
delete from public.registry_reviews where registry = 'must_not_miss';
alter table public.registry_reviews drop constraint registry_reviews_registry_check;
alter table public.registry_reviews add constraint registry_reviews_registry_check
  check (registry in ('medicines', 'lab_ranges', 'red_flags', 'case_types', 'conditions', 'specialist_packs'));
