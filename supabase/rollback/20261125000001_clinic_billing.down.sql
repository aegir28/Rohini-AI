-- Rollback for 20261125000001_clinic_billing.sql. DESTRUCTIVE: invoices, payments and refunds are dropped. Export them for
-- the accountant first (GET /admin/billing/invoices.csv). A partner on `past_due` is moved to `cancelled` (the old status
-- list has no past_due) and its paid period is forgotten.

drop function if exists public.clinic_billing_invoices(uuid);
drop function if exists public.billing_play_apply(uuid, text, text, text, text, timestamptz, boolean, boolean, boolean);
drop function if exists public.billing_play_partner(text);
drop function if exists public.clinic_billing_plan(uuid);
drop function if exists public.billing_event_record(text, text, text);
drop function if exists public.admin_billing_sweep();
drop function if exists public.billing_refund_apply(text, text, text, integer);
drop function if exists public.billing_payment_apply(uuid, text, text, integer, text);
drop function if exists public.admin_invoice_void(uuid);
drop function if exists public.admin_invoice_get(uuid);
drop function if exists public.admin_invoice_list(uuid, integer);
drop function if exists public.admin_invoice_create(uuid, integer, uuid, text, text);
drop function if exists public.admin_billing_settings_set(integer, integer, text, text, integer, boolean);
drop function if exists public.admin_billing_settings_get();

drop table if exists public.clinic_billing_events;
drop table if exists public.clinic_play_subscriptions;
drop table if exists public.clinic_invoice_refunds;
drop table if exists public.clinic_invoice_payments;
drop table if exists public.clinic_invoices;
drop table if exists public.clinic_invoice_counters;
drop table if exists public.clinic_billing_settings;

drop trigger if exists partners_trial_only_once on public.partners;
drop function if exists app_private.partners_trial_only_once();

update public.partners set subscription_status = 'cancelled', featured = false where subscription_status = 'past_due';
alter table public.partners drop constraint if exists partners_subscription_status_check;
alter table public.partners
  add constraint partners_subscription_status_check check (subscription_status in ('trial', 'active', 'cancelled'));
alter table public.partners drop column if exists grace_ends_at, drop column if exists paid_through;

-- Restore the 20261120000001 shapes.
create or replace function public.clinic_accepting(p_partner_id uuid)
returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from public.partners p
     where p.id = p_partner_id and p.active
       and (p.subscription_status = 'active'
            or (p.subscription_status = 'trial' and p.trial_ends_at > now()))
  )
$$;

create or replace function public.admin_partner_set_subscription(
  p_partner_id uuid, p_tier text, p_monthly_price_inr integer, p_status text default 'active'
)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if p_tier not in ('solo_doctor', 'clinic', 'hospital') then
    raise exception 'partner_subscription_invalid_tier' using errcode = 'PT004';
  end if;
  if p_status not in ('trial', 'active', 'cancelled') then
    raise exception 'partner_subscription_invalid_status' using errcode = 'PT005';
  end if;
  if p_status = 'trial' then
    raise exception 'partner_trial_already_used' using errcode = 'PT006';
  end if;
  update public.partners
     set subscription_tier = p_tier,
         monthly_price_inr = p_monthly_price_inr,
         subscription_status = p_status,
         trial_ends_at = null,
         featured = (p_tier = 'hospital' and p_status = 'active')
   where id = p_partner_id;
  return found;
end $$;
revoke all on function public.clinic_accepting(uuid), public.admin_partner_set_subscription(uuid, text, integer, text)
  from public, anon, authenticated, service_role;
grant execute on function public.admin_partner_set_subscription(uuid, text, integer, text) to app_system;
