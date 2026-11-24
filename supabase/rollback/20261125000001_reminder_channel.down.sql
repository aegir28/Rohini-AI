-- Undo 20261125000001_reminder_channel.sql. The backend must be on code that does not call these functions first
-- (ADVISORAI_REMINDER_CHANNEL_ENABLED unset). Dropping the tables deletes the consent records and the cost ledger: export them first.
drop function if exists public.reminder_cost_summary(date);
drop function if exists public.reminder_opt_out_by_phone(text);
drop function if exists public.reminder_delivery_status_update(text, text, text, text);
drop function if exists public.reminder_delivery_result(uuid, text, text, text);
drop function if exists public.reminder_delivery_claim(uuid, text, text, integer, integer);
drop function if exists public.reminder_target_for(uuid);
drop function if exists public.reminder_preference_get();
drop function if exists public.reminder_preference_set(text, text, text, text);
drop table if exists public.reminder_cost_ledger;
drop table if exists public.reminder_deliveries;
drop table if exists public.reminder_preferences;
