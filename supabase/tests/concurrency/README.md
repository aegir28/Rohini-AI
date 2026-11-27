# Slot race check (manual, throwaway database only)

Proves the per-clinic lock in `visit_request`: 30 connections ask for the same slot at the same moment; with capacity 2 exactly
2 succeed and 28 get `slot_unavailable`. Run it ONLY against a local or CI throwaway database, never a live one.

    psql -d <throwaway> -f supabase/tests/concurrency/visit_slot_race_setup.sql
    pgbench -n -c 30 -j 30 -t 1 -f supabase/tests/concurrency/visit_slot_race.pgbench <throwaway>
    psql -d <throwaway> -c "select outcome, count(*) from conc_results group by 1"

Result recorded 2026-11-27 on PostgreSQL 16 (local throwaway cluster): ok 2, slot_unavailable 28.
