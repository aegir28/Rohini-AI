-- A doctor can review a specialist knowledge pack like any other clinical registry.
begin;
create extension if not exists pgtap with schema extensions;
select * from no_plan();

select lives_ok($$select public.admin_set_registry_review('specialist_packs', 'cardiology', 'approved', gen_random_uuid(), 'checked')$$, 'a pack can be approved');
select is(public.admin_list_registry_reviews('specialist_packs')->0->>'status', 'approved', 'and the decision is stored');
select lives_ok($$select public.admin_set_registry_review('specialist_packs', 'cardiology', 'draft', gen_random_uuid(), null)$$, 'and put back to draft');
select throws_ok($$select public.admin_set_registry_review('specialist_pack', 'cardiology', 'approved', gen_random_uuid(), null)$$, null, null, 'a misspelt registry is still refused');

select * from finish();
rollback;
