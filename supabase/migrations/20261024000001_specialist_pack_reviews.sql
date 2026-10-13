-- Doctors may review the specialist knowledge packs (registry/specialists/<specialty>/pack.yaml) item by pack, like the other
-- clinical registries (additive: only the allowed registry names change).
-- Rollback: supabase/rollback/20261024000001_specialist_pack_reviews.down.sql
alter table public.registry_reviews drop constraint registry_reviews_registry_check;
alter table public.registry_reviews add constraint registry_reviews_registry_check
  check (registry in ('medicines', 'lab_ranges', 'red_flags', 'case_types', 'conditions', 'specialist_packs'));
