-- Reminder channel beyond the in-app push (WhatsApp / SMS). Design and costs: company/engineering/reminder-channel.md.
-- ADDITIVE: three new tables and eight functions; nothing existing is edited. NOT applied to any live database: it waits for
-- the founder's review and the registrations in the design note. Rollback: supabase/rollback/20261125000001_reminder_channel.down.sql.
--   * reminder_preferences: one row per patient. The patient's OWN opt-in: which channel, the phone number to use, when and under
--     which consent wording they agreed. A phone number is only ever stored together with a consent time. STOP (or the app)
--     sets opted_out_at; only the patient, in the app, can switch it on again.
--   * reminder_deliveries: at most ONE row per appointment (unique), so a reminder cannot be sent twice whatever the channel.
--     The row is claimed BEFORE the provider is called (same at-most-once rule as appointment_reminder_mark).
--   * reminder_cost_ledger: one row per message claimed, with the estimated cost in paise; reconcile against the provider invoice.
--   * No table grants at all: every read and write is a SECURITY DEFINER function. The patient's functions run as the patient
--     (auth.uid()); the rest are granted to app_system only. The phone number is never returned to a clinic or to the patient's
--     read function (only "has a number").

create table public.reminder_preferences (
  patient_user_id  uuid primary key references auth.users (id) on delete cascade,
  channel          text not null default 'push' check (channel in ('push', 'whatsapp', 'sms', 'none')),
  phone            text check (phone is null or phone ~ '^\+91[6-9][0-9]{9}$'),
  locale           text not null default 'en' check (locale in ('en', 'hi')),
  consent_at       timestamptz,
  consent_version  text check (consent_version is null or char_length(consent_version) between 1 and 40),
  opted_out_at     timestamptz,
  updated_at       timestamptz not null default now(),
  -- an external channel needs a number AND a recorded consent
  constraint reminder_external_needs_consent check (
    channel not in ('whatsapp', 'sms') or (phone is not null and consent_at is not null and consent_version is not null)
  )
);
create index reminder_preferences_phone_idx on public.reminder_preferences (phone) where phone is not null;
alter table public.reminder_preferences enable row level security;
alter table public.reminder_preferences force row level security;
revoke all on public.reminder_preferences from public, anon, authenticated, service_role;

create table public.reminder_deliveries (
  id                   uuid primary key default gen_random_uuid(),
  appointment_id       uuid not null unique references public.appointment_requests (id) on delete cascade,
  partner_id           uuid not null references public.partners (id) on delete cascade,
  channel              text not null check (channel in ('whatsapp', 'sms')),
  provider             text not null check (char_length(provider) between 1 and 40),
  provider_message_id  text check (provider_message_id is null or char_length(provider_message_id) <= 200),
  status               text not null default 'claimed' check (status in ('claimed', 'sent', 'delivered', 'read', 'failed')),
  error_code           text check (error_code is null or char_length(error_code) <= 80),
  created_at           timestamptz not null default now(),
  status_at            timestamptz not null default now()
);
create index reminder_deliveries_partner_day_idx on public.reminder_deliveries (partner_id, created_at);
create index reminder_deliveries_provider_msg_idx on public.reminder_deliveries (provider, provider_message_id)
  where provider_message_id is not null;
alter table public.reminder_deliveries enable row level security;
alter table public.reminder_deliveries force row level security;
revoke all on public.reminder_deliveries from public, anon, authenticated, service_role;

create table public.reminder_cost_ledger (
  id           uuid primary key default gen_random_uuid(),
  delivery_id  uuid not null unique references public.reminder_deliveries (id) on delete cascade,
  partner_id   uuid not null references public.partners (id) on delete cascade,
  channel      text not null check (channel in ('whatsapp', 'sms')),
  cost_paise   integer not null check (cost_paise >= 0),
  basis        text not null default 'estimate' check (basis in ('estimate', 'provider_reported')),
  created_at   timestamptz not null default now()
);
create index reminder_cost_ledger_partner_idx on public.reminder_cost_ledger (partner_id, created_at);
alter table public.reminder_cost_ledger enable row level security;
alter table public.reminder_cost_ledger force row level security;
revoke all on public.reminder_cost_ledger from public, anon, authenticated, service_role;

-- ── the patient's own choice ──────────────────────────────────────────────────────────────────
create or replace function public.reminder_preference_set(p_channel text, p_phone text, p_locale text, p_consent_version text)
returns void
language plpgsql security definer set search_path = '' as $$
declare v_owner uuid := auth.uid();
begin
  if v_owner is null then
    raise exception 'not signed in' using errcode = '28000';
  end if;
  if p_channel not in ('push', 'whatsapp', 'sms', 'none') then
    raise exception 'unknown channel' using errcode = '22023';
  end if;
  if p_channel in ('whatsapp', 'sms') then
    if p_phone is null or p_phone !~ '^\+91[6-9][0-9]{9}$' or p_consent_version is null or char_length(p_consent_version) = 0 then
      raise exception 'a valid number and the consent version are required' using errcode = '22023';
    end if;
    insert into public.reminder_preferences as r (patient_user_id, channel, phone, locale, consent_at, consent_version, opted_out_at, updated_at)
      values (v_owner, p_channel, p_phone, case when p_locale = 'hi' then 'hi' else 'en' end, now(), p_consent_version, null, now())
    on conflict (patient_user_id) do update
      set channel = excluded.channel, phone = excluded.phone, locale = excluded.locale, consent_at = now(),
          consent_version = excluded.consent_version, opted_out_at = null, updated_at = now();
  else
    -- push or none: any stored number and consent are erased, not just ignored
    insert into public.reminder_preferences as r (patient_user_id, channel, locale, opted_out_at, updated_at)
      values (v_owner, p_channel, case when p_locale = 'hi' then 'hi' else 'en' end,
              case when p_channel = 'none' then now() else null end, now())
    on conflict (patient_user_id) do update
      set channel = excluded.channel, phone = null, consent_at = null, consent_version = null,
          locale = excluded.locale, opted_out_at = excluded.opted_out_at, updated_at = now();
  end if;
end $$;

create or replace function public.reminder_preference_get()
returns table (channel text, locale text, has_phone boolean, consent_at timestamptz, opted_out_at timestamptz)
language sql stable security definer set search_path = '' as $$
  select p.channel, p.locale, p.phone is not null, p.consent_at, p.opted_out_at
    from public.reminder_preferences p where p.patient_user_id = auth.uid()
$$;

-- ── the backend's system role ─────────────────────────────────────────────────────────────────
-- Who has agreed to an external reminder. Returns nothing for a person who opted out or never consented.
create or replace function public.reminder_target_for(p_patient uuid)
returns table (channel text, phone text, locale text)
language sql stable security definer set search_path = '' as $$
  select p.channel, p.phone, p.locale
    from public.reminder_preferences p
   where p.patient_user_id = p_patient and p.channel in ('whatsapp', 'sms')
     and p.phone is not null and p.consent_at is not null and p.opted_out_at is null
$$;

-- Claim the one reminder of an appointment. outcome: 'claimed' (send it), 'duplicate' (already claimed: never send),
-- 'cap' (the clinic reached today's cap: do not send), 'not_due' (the appointment is not confirmed for tomorrow).
create or replace function public.reminder_delivery_claim(
  p_appointment uuid, p_channel text, p_provider text, p_daily_cap integer, p_cost_paise integer
)
returns table (outcome text, delivery_id uuid)
language plpgsql security definer set search_path = '' as $$
declare v_partner uuid; v_id uuid; v_today integer;
begin
  select r.partner_id into v_partner from public.appointment_requests r
   where r.id = p_appointment and r.status = 'confirmed' and r.preferred_date = public.ist_today() + 1;
  if v_partner is null then
    return query select 'not_due'::text, null::uuid; return;
  end if;
  if exists (select 1 from public.reminder_deliveries d where d.appointment_id = p_appointment) then
    return query select 'duplicate'::text, null::uuid; return;
  end if;
  select count(*) into v_today from public.reminder_deliveries d
   where d.partner_id = v_partner and (d.created_at at time zone 'Asia/Kolkata')::date = public.ist_today();
  if v_today >= p_daily_cap then
    return query select 'cap'::text, null::uuid; return;
  end if;
  insert into public.reminder_deliveries (appointment_id, partner_id, channel, provider)
    values (p_appointment, v_partner, p_channel, p_provider)
  on conflict (appointment_id) do nothing returning id into v_id;
  if v_id is null then
    return query select 'duplicate'::text, null::uuid; return;
  end if;
  insert into public.reminder_cost_ledger (delivery_id, partner_id, channel, cost_paise) values (v_id, v_partner, p_channel, p_cost_paise);
  return query select 'claimed'::text, v_id;
end $$;

-- What the provider answered to our send call.
create or replace function public.reminder_delivery_result(p_delivery uuid, p_status text, p_provider_message_id text, p_error_code text)
returns void
language sql security definer set search_path = '' as $$
  update public.reminder_deliveries
     set status = case when p_status in ('sent', 'failed') then p_status else status end,
         provider_message_id = coalesce(p_provider_message_id, provider_message_id),
         error_code = left(p_error_code, 80), status_at = now()
   where id = p_delivery and status = 'claimed'
$$;

-- A later delivery-status webhook. Moves forward only (sent < delivered < read); 'failed' may follow 'sent'.
create or replace function public.reminder_delivery_status_update(p_provider text, p_provider_message_id text, p_status text, p_error_code text)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if p_status not in ('sent', 'delivered', 'read', 'failed') then
    return false;
  end if;
  update public.reminder_deliveries d
     set status = p_status, error_code = case when p_status = 'failed' then left(p_error_code, 80) else d.error_code end, status_at = now()
   where d.provider = p_provider and d.provider_message_id = p_provider_message_id
     and (case d.status when 'claimed' then 0 when 'sent' then 1 when 'delivered' then 2 when 'read' then 3 else 4 end)
         < (case p_status when 'sent' then 1 when 'delivered' then 2 when 'read' then 3 else 4 end);
  return found;
end $$;

-- STOP received from a number: switch every account using that number to no reminders, and erase the number.
create or replace function public.reminder_opt_out_by_phone(p_phone text)
returns integer
language plpgsql security definer set search_path = '' as $$
declare v_n integer;
begin
  update public.reminder_preferences
     set channel = 'none', phone = null, consent_at = null, consent_version = null, opted_out_at = now(), updated_at = now()
   where phone = p_phone;
  get diagnostics v_n = row_count;
  return v_n;
end $$;

-- Messages and estimated cost per clinic and channel since a date (an aggregate: no patient, no number).
create or replace function public.reminder_cost_summary(p_since date)
returns table (partner_id uuid, channel text, messages bigint, cost_paise bigint)
language sql stable security definer set search_path = '' as $$
  select l.partner_id, l.channel, count(*), sum(l.cost_paise)::bigint
    from public.reminder_cost_ledger l
   where (l.created_at at time zone 'Asia/Kolkata')::date >= p_since
   group by l.partner_id, l.channel
$$;

-- ── grants ────────────────────────────────────────────────────────────────────────────────────
revoke all on function
  public.reminder_preference_set(text, text, text, text), public.reminder_preference_get(),
  public.reminder_target_for(uuid), public.reminder_delivery_claim(uuid, text, text, integer, integer),
  public.reminder_delivery_result(uuid, text, text, text), public.reminder_delivery_status_update(text, text, text, text),
  public.reminder_opt_out_by_phone(text), public.reminder_cost_summary(date)
  from public, anon, authenticated, service_role;
grant execute on function public.reminder_preference_set(text, text, text, text), public.reminder_preference_get() to authenticated;
grant execute on function
  public.reminder_target_for(uuid), public.reminder_delivery_claim(uuid, text, text, integer, integer),
  public.reminder_delivery_result(uuid, text, text, text), public.reminder_delivery_status_update(text, text, text, text),
  public.reminder_opt_out_by_phone(text), public.reminder_cost_summary(date)
  to app_system;
