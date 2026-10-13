-- Reverses 20261023000001_accuracy_and_clinical_review.sql.
drop function if exists public.admin_accuracy_dashboard(int);
drop function if exists public.admin_sample_queue(int);
drop function if exists public.admin_mark_sample_rating(uuid, text, text);
drop function if exists public.admin_list_sample_ratings(int);
drop function if exists public.admin_add_sample_rating(uuid, uuid, uuid, text, text);
drop function if exists public.admin_list_registry_reviews(text);
drop function if exists public.admin_set_registry_review(text, text, text, uuid, text);
drop table if exists public.sample_ratings;
drop table if exists public.registry_reviews;
alter table public.eval_runs drop column if exists suite;
