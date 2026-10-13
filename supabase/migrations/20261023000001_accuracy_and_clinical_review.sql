-- Accuracy tracking and the clinicians' review area (additive).
--   * eval_runs.suite: which suite a scored run belongs to ('ai' = the offline harness, 'gold' = the accuracy gold set).
--   * registry_reviews: a doctor's decision on one item of a reviewed registry (a medicine, a usual lab range, a warning
--     sign list, a case-type rule): draft or approved, who decided and when. The registries in the repository stay the
--     source of the wording; an approval here is exported into them by backend/scripts/apply_reviews.py (a reviewed commit).
--   * sample_ratings: a doctor's rating of one report (correct / minor error / major error) with a comment. A rating
--     can become a regression case. Reports offered for rating are synthetic ones only.
-- Nothing here is patient data. No API role can read or write these tables; only the SECURITY DEFINER functions below
-- (executable by app_system only, and the backend then allows named administrators only) touch them.
-- Rollback: supabase/rollback/20261023000001_accuracy_and_clinical_review.down.sql

alter table public.eval_runs add column suite text not null default 'ai' check (suite ~ '^[a-z][a-z0-9_]{0,29}$');

create table public.registry_reviews (
  id               uuid primary key default gen_random_uuid(),
  registry         text not null check (registry in ('medicines', 'lab_ranges', 'red_flags', 'case_types', 'conditions')),
  item_key         text not null check (item_key ~ '^[A-Za-z0-9_.+ -]{1,120}$'),
  status           text not null check (status in ('draft', 'approved')),
  reviewer_user_id uuid not null,
  note             text check (note is null or char_length(note) <= 1000),
  reviewed_at      timestamptz not null default now(),
  constraint registry_reviews_item_key unique (registry, item_key)
);
alter table public.registry_reviews enable row level security;
alter table public.registry_reviews force row level security;
revoke all on public.registry_reviews from public, anon, authenticated, service_role;

create table public.sample_ratings (
  id            uuid primary key default gen_random_uuid(),
  created_at    timestamptz not null default now(),
  rater_user_id uuid not null,
  run_id        uuid not null,
  case_id       uuid,
  rating        text not null check (rating in ('correct', 'minor_error', 'major_error')),
  comment       text check (comment is null or char_length(comment) <= 2000),
  status        text not null default 'new' check (status in ('new', 'regression_drafted', 'closed')),
  draft_case    text check (draft_case is null or draft_case ~ '^[A-Za-z0-9_.-]{1,80}$'),
  constraint sample_ratings_one_per_rater unique (run_id, rater_user_id)
);
create index sample_ratings_created_idx on public.sample_ratings (created_at desc);
alter table public.sample_ratings enable row level security;
alter table public.sample_ratings force row level security;
revoke all on public.sample_ratings from public, anon, authenticated, service_role;

create function public.admin_set_registry_review(
  p_registry text, p_item text, p_status text, p_reviewer uuid, p_note text
) returns void language plpgsql security definer set search_path = '' as $$
begin
  insert into public.registry_reviews (registry, item_key, status, reviewer_user_id, note)
  values (p_registry, p_item, p_status, p_reviewer, p_note)
  on conflict (registry, item_key) do update
    set status = excluded.status, reviewer_user_id = excluded.reviewer_user_id, note = excluded.note, reviewed_at = now();
end $$;

create function public.admin_list_registry_reviews(p_registry text default null) returns jsonb
language sql stable security definer set search_path = '' as $$
select coalesce(jsonb_agg(jsonb_build_object('registry', registry, 'item', item_key, 'status', status, 'note', note,
                                             'reviewed_at', reviewed_at) order by registry, item_key), '[]'::jsonb)
from public.registry_reviews where p_registry is null or registry = p_registry;
$$;

create function public.admin_add_sample_rating(
  p_rater uuid, p_run uuid, p_case uuid, p_rating text, p_comment text
) returns uuid language plpgsql security definer set search_path = '' as $$
declare v_id uuid;
begin
  insert into public.sample_ratings (rater_user_id, run_id, case_id, rating, comment)
  values (p_rater, p_run, p_case, p_rating, p_comment)
  on conflict (run_id, rater_user_id) do update set rating = excluded.rating, comment = excluded.comment
  returning id into v_id;
  return v_id;
end $$;

create function public.admin_list_sample_ratings(p_limit int default 50) returns jsonb
language sql stable security definer set search_path = '' as $$
select coalesce(jsonb_agg(to_jsonb(r) order by r.created_at desc), '[]'::jsonb)
from (select id, created_at, run_id, case_id, rating, comment, status, draft_case
        from public.sample_ratings order by created_at desc limit least(greatest(p_limit, 1), 200)) r;
$$;

create function public.admin_mark_sample_rating(p_id uuid, p_status text, p_draft text) returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  update public.sample_ratings set status = p_status, draft_case = coalesce(p_draft, draft_case) where id = p_id;
  return found;
end $$;

-- Reports offered to a doctor: random, synthetic ones only (a real person's report is reviewed only when they send it in),
-- not yet rated by anyone. Only the short text a doctor needs: the headline lines and the title.
create function public.admin_sample_queue(p_limit int default 5) returns jsonb
language sql stable security definer set search_path = '' as $$
select coalesce(jsonb_agg(to_jsonb(q)), '[]'::jsonb)
from (
  select a.run_id, a.case_id, a.created_at,
         a.payload->>'title_suggestion' as title,
         (select coalesce(jsonb_agg(l->'text'->>'en'), '[]'::jsonb)
            from jsonb_array_elements(case when jsonb_typeof(a.payload->'in_short') = 'array' then a.payload->'in_short' else '[]'::jsonb end) l) as in_short
    from public.analysis_artifacts a
   where a.kind = 'case_report' and a.status = 'ok' and (a.payload->>'synthetic')::boolean is true
     and not exists (select 1 from public.sample_ratings r where r.run_id = a.run_id)
   order by random() limit least(greatest(p_limit, 1), 20)
) q;
$$;

-- Accuracy over time: the stored gold-set runs and the doctors' ratings per day.
create function public.admin_accuracy_dashboard(p_days int default 90) returns jsonb
language sql stable security definer set search_path = '' as $$
with since as (select (now() - make_interval(days => least(greatest(p_days, 1), 366))) as t)
select jsonb_build_object(
  'runs', coalesce((select jsonb_agg(jsonb_build_object('created_at', e.created_at, 'git_sha', e.git_sha, 'cases', e.cases,
                                                        'passed', e.passed, 'scores', e.scores) order by e.created_at)
                      from public.eval_runs e, since s where e.suite = 'gold' and e.created_at >= s.t), '[]'::jsonb),
  'ratings', coalesce((select jsonb_agg(jsonb_build_object('day', day, 'rating', rating, 'count', n) order by day, rating)
                         from (select date_trunc('day', r.created_at)::date as day, r.rating, count(*) as n
                                 from public.sample_ratings r, since s where r.created_at >= s.t group by 1, 2) x), '[]'::jsonb));
$$;

revoke all on function public.admin_set_registry_review(text, text, text, uuid, text) from public, anon, authenticated, service_role;
revoke all on function public.admin_list_registry_reviews(text) from public, anon, authenticated, service_role;
revoke all on function public.admin_add_sample_rating(uuid, uuid, uuid, text, text) from public, anon, authenticated, service_role;
revoke all on function public.admin_list_sample_ratings(int) from public, anon, authenticated, service_role;
revoke all on function public.admin_mark_sample_rating(uuid, text, text) from public, anon, authenticated, service_role;
revoke all on function public.admin_sample_queue(int) from public, anon, authenticated, service_role;
revoke all on function public.admin_accuracy_dashboard(int) from public, anon, authenticated, service_role;
grant execute on function public.admin_set_registry_review(text, text, text, uuid, text) to app_system;
grant execute on function public.admin_list_registry_reviews(text) to app_system;
grant execute on function public.admin_add_sample_rating(uuid, uuid, uuid, text, text) to app_system;
grant execute on function public.admin_list_sample_ratings(int) to app_system;
grant execute on function public.admin_mark_sample_rating(uuid, text, text) to app_system;
grant execute on function public.admin_sample_queue(int) to app_system;
grant execute on function public.admin_accuracy_dashboard(int) to app_system;
