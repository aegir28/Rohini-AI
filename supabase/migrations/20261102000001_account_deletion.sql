-- Deleting an account (Google Play requires an in-app way). NOT APPLIED by the repo: apply it by hand (see
-- docs/account-deletion-plan.md, which also holds the dry run).
--
-- What is REMOVED for the person: the auth user (the backend does this through the Supabase Auth admin API) and, through
-- the existing `on delete cascade` keys from auth.users, the profile, family people, cases, documents, chat messages,
-- analyses, usage rows, credit orders and credit ledger. The stored files are removed by the backend first.
--
-- What is KEPT, and anonymised: PAID credit orders only (amount, quantity, currency, provider order and payment ids,
-- date). They are the money record for accounting and refunds and do not name the person: the owner id is NOT copied, the
-- row gets a fresh random id. The credit ledger is NOT kept (credits are not money; it only describes the person's
-- usage). The audit log is append-only and has no foreign keys: its earlier rows keep the (pseudonymous) actor id, and
-- the deletion itself is written with no actor and a one-way hash of the id as target. [LAWYER REVIEW] of what must be kept.
--
-- Additive only. Rollback: supabase/rollback/20261102000001_account_deletion.down.sql.

create table public.account_erasure_orders (
  id                uuid primary key default gen_random_uuid(),
  provider          text not null check (provider in ('razorpay', 'google_play')),
  provider_order_id text not null,
  quantity          integer not null check (quantity > 0),
  amount_paise      integer not null check (amount_paise > 0),
  currency          text not null,
  payment_id        text not null,
  paid_at           timestamptz not null,
  archived_at       timestamptz not null default now(),
  constraint account_erasure_orders_provider_order_key unique (provider, provider_order_id)
);
alter table public.account_erasure_orders enable row level security;
alter table public.account_erasure_orders force row level security;
revoke all on public.account_erasure_orders from public, anon, authenticated, service_role;

-- Copies the person's paid orders without the owner, and returns how many paid orders there were. Safe to call again
-- (the unique key makes a repeat change nothing). It deletes nothing: the auth-user delete does that by cascade.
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
revoke all on function public.account_erase_prepare(uuid) from public, anon, authenticated, service_role;
grant execute on function public.account_erase_prepare(uuid) to app_system;
