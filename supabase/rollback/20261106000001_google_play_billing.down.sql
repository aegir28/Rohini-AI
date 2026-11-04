-- Reverses 20261106000001_google_play_billing.sql.
-- Refuses to run if any Google Play order or notice exists (dropping the provider value would orphan real money records).
-- Ledger rows already written for Google purchases stay: they are ordinary ledger rows.
do $$
begin
  if exists (select 1 from public.credit_orders where provider = 'google_play')
     or exists (select 1 from public.credit_payment_events where provider = 'google_play') then
    raise exception 'refusing to roll back: google_play orders or notices exist';
  end if;
end $$;

drop function if exists public.credit_play_event_record(text, text, text, text);
drop function if exists public.credit_play_purchase_void(text, text, integer);
drop function if exists public.credit_play_purchase_apply(uuid, text, text, text, text);
drop function if exists public.credit_play_products_get();
drop index if exists public.credit_orders_play_token_key;
alter table public.credit_payment_events drop constraint if exists credit_payment_events_provider_check;
alter table public.credit_payment_events add constraint credit_payment_events_provider_check check (provider in ('razorpay'));
alter table public.credit_orders drop constraint if exists credit_orders_provider_check;
alter table public.credit_orders add constraint credit_orders_provider_check check (provider in ('razorpay'));
alter table public.credit_settings drop constraint if exists credit_settings_play_products_valid;
alter table public.credit_settings drop column if exists play_products;
drop function if exists app_private.credit_play_products_valid(jsonb);
