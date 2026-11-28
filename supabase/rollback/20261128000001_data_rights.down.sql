-- Undo 20261128000001_data_rights.sql. The backend must be on code that does not call these functions first.
-- Dropping support_tickets deletes every privacy concern and wrong-report ticket: export them first.
-- account_erase_prepare goes back to the 20261102000001 body (paid-order anonymisation only).
create or replace function public.account_erase_prepare(p_owner uuid) returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_count integer;
begin
  perform pg_advisory_xact_lock(hashtextextended('account_erase:' || p_owner::text, 0));
  insert into public.account_erasure_orders (provider, provider_order_id, quantity, amount_paise, currency, payment_id, paid_at)
    select o.provider, o.provider_order_id, o.quantity, o.amount_paise, o.currency, o.payment_id, o.paid_at
    from public.credit_orders o
    where o.owner_user_id = p_owner and o.status = 'paid'
    on conflict (provider, provider_order_id) do nothing;
  select count(*)::integer into v_count from public.credit_orders where owner_user_id = p_owner and status = 'paid';
  return v_count;
end $$;
drop function if exists public.consent_withdraw_all();
drop function if exists public.my_data_counts();
drop function if exists public.export_my_data();
drop function if exists public.admin_support_ticket_set(uuid, text, text);
drop function if exists public.admin_support_ticket_list(integer);
drop function if exists public.support_ticket_list_mine();
drop function if exists public.support_ticket_create(text, uuid, text);
drop table if exists public.support_tickets;
