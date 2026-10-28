-- Reverses 20261102000001_account_deletion.sql (the anonymised paid-order records are dropped with the table:
-- export them first if any accounts were deleted).
drop function if exists public.account_erase_prepare(uuid);
drop table if exists public.account_erasure_orders;
