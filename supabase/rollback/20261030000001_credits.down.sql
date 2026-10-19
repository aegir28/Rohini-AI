-- Reverses 20261030000001_credits.sql (balances, orders and the ledger are dropped with their data).
drop trigger if exists profiles_signup_credits on public.profiles;
drop function if exists app_private.profiles_signup_credits();
drop function if exists public.credits_apply(uuid, integer, text, text, text);
drop function if exists public.credits_refund_run(uuid);
drop function if exists public.credits_balance(uuid);
drop function if exists public.credits_history(uuid, integer);
drop function if exists public.credit_order_create(uuid, text, integer, integer);
drop function if exists public.credit_order_mark_paid(text, text, integer);
drop function if exists public.credit_order_owner(text);
drop function if exists public.credit_settings_get();
drop function if exists public.credit_settings_set(integer);
drop table if exists public.credit_ledger;
drop function if exists app_private.credit_ledger_append_only();
drop table if exists public.credit_orders;
drop table if exists public.credit_settings;
