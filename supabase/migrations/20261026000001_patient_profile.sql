begin;

alter table public.profiles
  add column if not exists patient_age_years integer,
  add column if not exists patient_age_months integer,
  add column if not exists patient_age_group text,
  add column if not exists patient_sex text,
  add column if not exists patient_profile_updated_at timestamptz;

alter table public.profiles
  add constraint profiles_patient_age_years_check check (patient_age_years is null or patient_age_years between 0 and 120),
  add constraint profiles_patient_age_months_check check (patient_age_months is null or patient_age_months between 0 and 11),
  add constraint profiles_patient_age_group_check check (patient_age_group is null or patient_age_group in ('newborn','infant','child','adolescent','adult','older_adult','unknown')),
  add constraint profiles_patient_sex_check check (patient_sex is null or patient_sex in ('F','M','X'));

grant update (patient_age_years, patient_age_months, patient_age_group, patient_sex, patient_profile_updated_at)
  on public.profiles to authenticated;

commit;
