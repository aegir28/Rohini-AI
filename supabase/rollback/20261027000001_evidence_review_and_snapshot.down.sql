-- Reverses 20261027000001_evidence_review_and_snapshot.sql (the review trail is dropped with its data).
drop table if exists public.evidence_reviews;
drop function if exists app_private.evidence_reviews_append_only();
drop trigger if exists patients_snapshot_frozen on public.patients;
drop function if exists app_private.patients_snapshot_frozen();
alter table public.patients drop constraint if exists patients_age_group_check, drop constraint if exists patients_age_months_check;
alter table public.patients drop column if exists age_group, drop column if exists age_months;
revoke select (age_months, age_group) on public.patients from app_system;
