-- Rollback for 20261117000001_partner_codes.sql.

drop function if exists public.admin_partner_list();
drop function if exists public.admin_partner_set_active(uuid, boolean);
drop function if exists public.admin_partner_create(text, text, integer, uuid);
drop function if exists public.partner_redeem(uuid, text);
drop function if exists public.partner_code_check(uuid, text);

alter table public.credit_ledger drop constraint credit_ledger_reason_check;
alter table public.credit_ledger add constraint credit_ledger_reason_check
  check (reason in ('signup', 'purchase', 'analysis', 'refund', 'admin_grant', 'admin_adjust'));

drop table if exists public.partner_redemptions;
drop table if exists public.partners;
