-- Reverses 20261103000001_razorpay_credit_packs_and_refunds.sql.
-- Drops the packs, pack ids, payment notices and refund records (their data goes with them). Ledger rows already written
-- with reason 'refund' by credit_order_refund() stay: they are ordinary ledger rows. If a balance is negative when this
-- runs, the restored credits_apply() simply refuses spends until a purchase brings it back above zero.

-- the original credits_apply (from 20261030000001_credits.sql)
create or replace function public.credits_apply(
  p_owner uuid, p_delta integer, p_reason text, p_ref text, p_note text default null
) returns integer
language plpgsql security definer set search_path = '' as $$
declare
  v_balance integer;
begin
  perform pg_advisory_xact_lock(hashtextextended('credits:' || p_owner::text, 0));
  if exists (select 1 from public.credit_ledger where owner_user_id = p_owner and ref = p_ref) then
    return (select coalesce(sum(delta), 0)::integer from public.credit_ledger where owner_user_id = p_owner);
  end if;
  select coalesce(sum(delta), 0)::integer into v_balance from public.credit_ledger where owner_user_id = p_owner;
  if v_balance + p_delta < 0 then
    raise exception 'insufficient_credits' using errcode = 'CR001';
  end if;
  insert into public.credit_ledger (owner_user_id, delta, reason, ref, note) values (p_owner, p_delta, p_reason, p_ref, p_note);
  return v_balance + p_delta;
end $$;

drop function if exists public.credit_order_refund(text, text, integer);
drop function if exists public.credit_event_record(text, text, text, text);
drop function if exists public.credit_order_create_pack(uuid, text, text, integer, integer);
drop function if exists public.credit_packs_set(jsonb);
drop function if exists public.credit_packs_get();
drop table if exists public.credit_refunds;
drop table if exists public.credit_payment_events;
alter table public.credit_orders drop column if exists pack_id;
alter table public.credit_settings drop constraint if exists credit_settings_packs_valid;
alter table public.credit_settings drop column if exists packs;
drop function if exists app_private.credit_packs_valid(jsonb);
