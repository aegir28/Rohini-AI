-- A doctor can review a must-not-miss rule like any other clinical registry.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

select lives_ok($$select public.admin_set_registry_review('must_not_miss', 'chest_pain', 'approved', gen_random_uuid(), 'checked')$$, 'a rule can be approved');
select is(public.admin_list_registry_reviews('must_not_miss')->0->>'status', 'approved', 'and the decision is stored');
select throws_ok($$select public.admin_set_registry_review('must_not_mis', 'chest_pain', 'approved', gen_random_uuid(), null)$$, null, null, 'a misspelt registry is still refused');

select * from finish();
rollback;
