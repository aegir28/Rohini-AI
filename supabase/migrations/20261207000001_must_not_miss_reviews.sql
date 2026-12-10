-- Doctors may review the must-not-miss rules (registry/must_not_miss.yaml) rule by rule, like the other clinical
-- registries (additive: only the allowed registry names change).
-- Rollback: supabase/rollback/20261207000001_must_not_miss_reviews.down.sql
alter table public.registry_reviews drop constraint registry_reviews_registry_check;
alter table public.registry_reviews add constraint registry_reviews_registry_check
  check (registry in ('medicines', 'lab_ranges', 'red_flags', 'case_types', 'conditions', 'specialist_packs', 'must_not_miss'));
