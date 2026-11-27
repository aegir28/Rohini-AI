-- Reverses 20261026000001_patient_profile.sql. The saved patient profile (age, sex) on every account is dropped; cases
-- keep their own frozen snapshot on public.patients (added by 20261027000001), which is reversed separately.
-- Added by the rollback rehearsal: this migration had no rollback file.
alter table public.profiles
  drop constraint if exists profiles_patient_age_years_check,
  drop constraint if exists profiles_patient_age_months_check,
  drop constraint if exists profiles_patient_age_group_check,
  drop constraint if exists profiles_patient_sex_check;
alter table public.profiles
  drop column if exists patient_age_years,
  drop column if exists patient_age_months,
  drop column if exists patient_age_group,
  drop column if exists patient_sex,
  drop column if exists patient_profile_updated_at;
