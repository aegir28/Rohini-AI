-- Clinic subscription billing, so the first paid clinics do not depend on hand-run SQL.
-- DESIGN: company/engineering/clinic-billing.md. Inert until the backend flag ADVISORAI_CLINIC_BILLING_ENABLED is on.
-- THE PAYING PATH IS GOOGLE PLAY (the founder's decision): a clinic subscribes in Google Play; the backend asks Google
-- about the purchase and records its state here. A manual invoice (bank/UPI) stays as a documented FALLBACK for the first
-- clinics, and the invoice record is also what the founder's CA reads.
--   * partners gains `paid_through` (the end of the period last paid for) and `grace_ends_at`, and a fourth status,
--     `past_due`. Status moves: trial -> active (a payment) -> past_due (payment problem, or period over) -> cancelled
--     (grace over, expired, refunded); a payment from past_due or cancelled returns to active. Nothing returns to trial.
--   * one-time trial: OUR OWN 30 days, given when the partner is created (Play cannot enforce "once per clinic": its
--     free-trial offers are per Google account). A trigger refuses any move back to `trial`.
--   * clinic_play_subscriptions: one row per Google purchase token, stored ONLY as a SHA-256 hash (never the token), with
--     the state Google reported. billing_play_apply() maps it onto the partner. A purchase is bound to a clinic by the
--     obfuscated account id the app attaches (sha256 of 'clinic:<partner id>'), never by what the phone says.
--   * clinic_billing_settings: ONE row. The default price used on MANUAL invoices (a PLACEHOLDER the founder confirms), the GST
--     rate, the SAC code and the invoice prefix are VALUES, not code. `tax_confirmed` stays false until the accountant has
--     confirmed rate, SAC code and invoice format. The price a clinic pays in Play is set in Play Console, never here.
--   * clinic_invoices / payments / refunds: the manual-invoice path and the CA's record. Tax figures are copied at the
--     time, the number is gap-free, the buyer is a business (name, GSTIN), never a patient. No patient data in any table.
--   * clinic_billing_events: audit trail of notices (ids only), unique per id so a repeat changes nothing.
--   * clinic_billing_plan / clinic_billing_invoices: what a clinic MEMBER may read about its own plan (as themselves).
-- Rollback: supabase/rollback/20261125000002_clinic_billing.down.sql.

-- ── partners: status and period ────────────────────────────────────────────────────────────────
alter table public.partners drop constraint if exists partners_subscription_status_check;
alter table public.partners
  add constraint partners_subscription_status_check
  check (subscription_status in ('trial', 'active', 'past_due', 'cancelled'));
alter table public.partners
  add column paid_through   timestamptz,
  add column grace_ends_at  timestamptz;

-- The free trial is given once, when the partner is created. Nothing may put a partner back on it.
create or replace function app_private.partners_trial_only_once() returns trigger set search_path = ''
language plpgsql as $$
begin
  if new.subscription_status = 'trial' and old.subscription_status <> 'trial' then
    raise exception 'partner_trial_already_used' using errcode = 'PT006';
  end if;
  return new;
end $$;
create trigger partners_trial_only_once before update of subscription_status on public.partners
  for each row execute function app_private.partners_trial_only_once();

-- ── settings (one row) ─────────────────────────────────────────────────────────────────────────
create table public.clinic_billing_settings (
  id                        boolean primary key default true check (id),
  default_monthly_price_inr integer not null default 1999 check (default_monthly_price_inr between 0 and 1000000),
  gst_rate_bp               integer not null default 1800 check (gst_rate_bp between 0 and 5000),
  sac_code                  text not null default 'TO_CONFIRM' check (char_length(sac_code) between 1 and 12),
  invoice_prefix            text not null default 'RAI' check (invoice_prefix ~ '^[A-Z0-9]{2,8}$'),
  grace_days                integer not null default 7 check (grace_days between 0 and 60),
  tax_confirmed             boolean not null default false,
  updated_at                timestamptz not null default now()
);
insert into public.clinic_billing_settings default values;
comment on column public.clinic_billing_settings.default_monthly_price_inr is 'PLACEHOLDER 1999: the founder confirms the price.';
comment on column public.clinic_billing_settings.gst_rate_bp is 'PLACEHOLDER (basis points): the accountant confirms the rate. Never final.';
comment on column public.clinic_billing_settings.sac_code is 'PLACEHOLDER: the accountant confirms the SAC code.';
alter table public.clinic_billing_settings enable row level security;
alter table public.clinic_billing_settings force row level security;
revoke all on public.clinic_billing_settings from public, anon, authenticated, service_role;

-- ── invoices ───────────────────────────────────────────────────────────────────────────────────
create table public.clinic_invoice_counters (
  series  text primary key check (char_length(series) between 3 and 40),
  last_no integer not null default 0 check (last_no >= 0)
);
alter table public.clinic_invoice_counters enable row level security;
alter table public.clinic_invoice_counters force row level security;
revoke all on public.clinic_invoice_counters from public, anon, authenticated, service_role;

create table public.clinic_invoices (
  id                  uuid primary key default gen_random_uuid(),
  partner_id          uuid not null references public.partners (id) on delete restrict,
  invoice_number      text not null unique check (char_length(invoice_number) between 3 and 40),
  period_months       integer not null check (period_months between 1 and 12),
  base_amount_paise   integer not null check (base_amount_paise >= 0),
  gst_rate_bp         integer not null check (gst_rate_bp between 0 and 5000),
  gst_amount_paise    integer not null check (gst_amount_paise >= 0),
  total_paise         integer not null check (total_paise = base_amount_paise + gst_amount_paise),
  currency            text not null default 'INR' check (currency = 'INR'),
  sac_code            text not null check (char_length(sac_code) between 1 and 12),
  tax_confirmed       boolean not null default false,
  buyer_name          text check (buyer_name is null or char_length(buyer_name) between 1 and 200),
  buyer_gstin         text check (buyer_gstin is null or buyer_gstin ~ '^[0-9A-Z]{15}$'),
  status              text not null default 'issued'
                      check (status in ('issued', 'paid', 'void', 'partially_refunded', 'refunded')),
  created_by          uuid,
  created_at          timestamptz not null default now(),
  paid_at             timestamptz
);
create index clinic_invoices_partner_idx on public.clinic_invoices (partner_id, created_at desc);
alter table public.clinic_invoices enable row level security;
alter table public.clinic_invoices force row level security;
revoke all on public.clinic_invoices from public, anon, authenticated, service_role;

create table public.clinic_invoice_payments (
  id                  uuid primary key default gen_random_uuid(),
  invoice_id          uuid not null references public.clinic_invoices (id) on delete restrict,
  partner_id          uuid not null references public.partners (id) on delete restrict,
  provider            text not null check (provider in ('manual')),
  provider_payment_id text not null check (char_length(provider_payment_id) between 1 and 200),
  amount_paise        integer not null check (amount_paise > 0),
  currency            text not null default 'INR' check (currency = 'INR'),
  created_at          timestamptz not null default now(),
  constraint clinic_invoice_payments_key unique (provider, provider_payment_id),
  constraint clinic_invoice_payments_one_per_invoice unique (invoice_id)
);
alter table public.clinic_invoice_payments enable row level security;
alter table public.clinic_invoice_payments force row level security;
revoke all on public.clinic_invoice_payments from public, anon, authenticated, service_role;

create table public.clinic_invoice_refunds (
  id                 uuid primary key default gen_random_uuid(),
  payment_id         uuid not null references public.clinic_invoice_payments (id) on delete restrict,
  provider_refund_id text not null check (char_length(provider_refund_id) between 1 and 200),
  amount_paise       integer not null check (amount_paise > 0),
  created_at         timestamptz not null default now(),
  constraint clinic_invoice_refunds_key unique (provider_refund_id)
);
alter table public.clinic_invoice_refunds enable row level security;
alter table public.clinic_invoice_refunds force row level security;
revoke all on public.clinic_invoice_refunds from public, anon, authenticated, service_role;

create table public.clinic_billing_events (
  id         uuid primary key default gen_random_uuid(),
  event_id   text not null check (char_length(event_id) between 1 and 200),
  event_type text not null check (char_length(event_type) between 1 and 80),
  ref_id     text check (ref_id is null or char_length(ref_id) <= 200),
  created_at timestamptz not null default now(),
  constraint clinic_billing_events_key unique (event_id)
);
alter table public.clinic_billing_events enable row level security;
alter table public.clinic_billing_events force row level security;
revoke all on public.clinic_billing_events from public, anon, authenticated, service_role;

-- ── Google Play subscriptions ──────────────────────────────────────────────────────────────────
-- One row per Google purchase token (hash only). `state` is OUR word for what Google reported: active, canceling (the clinic
-- turned renewal off: access until the end of the period), grace (payment failed, Google still gives access), on_hold and
-- paused (no access), expired, refunded (revoked), pending (not paid yet).
create table public.clinic_play_subscriptions (
  token_hash      text primary key check (token_hash ~ '^[0-9a-f]{64}$'),
  partner_id      uuid not null references public.partners (id) on delete restrict,
  product_id      text not null check (product_id ~ '^[a-z0-9_.-]{3,100}$'),
  latest_order_id text check (latest_order_id is null or char_length(latest_order_id) <= 100),
  state           text not null check (state in ('active', 'canceling', 'grace', 'on_hold', 'paused', 'expired', 'refunded', 'pending')),
  expiry_time     timestamptz,
  auto_renewing   boolean not null default false,
  acknowledged    boolean not null default false,
  created_at      timestamptz not null default now(),
  updated_at      timestamptz not null default now()
);
create index clinic_play_subscriptions_partner_idx on public.clinic_play_subscriptions (partner_id, updated_at desc);
alter table public.clinic_play_subscriptions enable row level security;
alter table public.clinic_play_subscriptions force row level security;
revoke all on public.clinic_play_subscriptions from public, anon, authenticated, service_role;

-- The clinic a purchase belongs to, from the obfuscated account id the app attached: sha256('clinic:' || partner id).
create or replace function public.billing_play_partner(p_account_hash text)
returns uuid
language sql stable security definer set search_path = '' as $$
  select p.id from public.partners p
   where encode(sha256(convert_to('clinic:' || p.id::text, 'utf8')), 'hex') = lower(p_account_hash)
$$;

-- Records what Google says about one subscription token and maps it onto the clinic:
--   active / canceling -> active, paid until the period's end;  grace -> past_due, access until the grace end;
--   on_hold / paused -> past_due, no access;  expired / refunded -> cancelled;  pending -> recorded, clinic unchanged.
-- Safe to repeat (it states a fact, it does not add). A token cannot move to another clinic (BL008). An old token ending
-- never cancels a clinic that has another live subscription (a clinic that re-subscribed). p_force_ended = true is for a
-- revocation notice (a refund), which ends access at once.
create or replace function public.billing_play_apply(
  p_partner uuid, p_token_hash text, p_product_id text, p_order_id text, p_state text, p_expiry timestamptz,
  p_auto_renewing boolean, p_acknowledged boolean, p_force_ended boolean default false
)
returns table (o_partner uuid, o_status text, o_changed boolean)
language plpgsql security definer set search_path = '' as $$
declare
  prev public.clinic_play_subscriptions%rowtype;
  v_state text := case when p_force_ended then 'refunded' else p_state end;
  v_other boolean := false;
  v_status text;
  v_before text;
begin
  if not exists (select 1 from public.partners p where p.id = p_partner) then
    raise exception 'invoice_partner_not_found' using errcode = 'BL002';
  end if;
  select * into prev from public.clinic_play_subscriptions s where s.token_hash = p_token_hash for update;
  if found and prev.partner_id <> p_partner then
    raise exception 'play_token_other_clinic' using errcode = 'BL008';
  end if;
  insert into public.clinic_play_subscriptions as s
    (token_hash, partner_id, product_id, latest_order_id, state, expiry_time, auto_renewing, acknowledged)
  values (p_token_hash, p_partner, p_product_id, p_order_id, v_state, p_expiry, p_auto_renewing, p_acknowledged)
  on conflict (token_hash) do update
    set state = excluded.state, expiry_time = excluded.expiry_time,
        latest_order_id = coalesce(excluded.latest_order_id, s.latest_order_id),
        auto_renewing = excluded.auto_renewing, acknowledged = s.acknowledged or excluded.acknowledged, updated_at = now();
  select p.subscription_status into v_before from public.partners p where p.id = p_partner;
  if v_state in ('active', 'canceling') then
    update public.partners
       set subscription_status = 'active', paid_through = p_expiry, grace_ends_at = null, trial_ends_at = null,
           featured = (subscription_tier = 'hospital')
     where id = p_partner;
  elsif v_state = 'grace' then
    update public.partners
       set subscription_status = 'past_due', paid_through = p_expiry, grace_ends_at = p_expiry, trial_ends_at = null, featured = false
     where id = p_partner;
  elsif v_state in ('on_hold', 'paused') then
    update public.partners
       set subscription_status = 'past_due', grace_ends_at = null, trial_ends_at = null, featured = false
     where id = p_partner;
  elsif v_state in ('expired', 'refunded') then
    select exists (
      select 1 from public.clinic_play_subscriptions s
       where s.partner_id = p_partner and s.token_hash <> p_token_hash and s.state in ('active', 'canceling', 'grace')
         and s.expiry_time > now()
    ) into v_other;
    if p_force_ended or not v_other then
      update public.partners
         set subscription_status = 'cancelled', grace_ends_at = null, trial_ends_at = null,
             paid_through = case when p_force_ended then null else paid_through end, featured = false
       where id = p_partner;
    end if;
  end if;
  select p.subscription_status into v_status from public.partners p where p.id = p_partner;
  return query select p_partner, v_status, v_status is distinct from v_before;
end $$;

-- ── status helpers ─────────────────────────────────────────────────────────────────────────────
-- A partner takes cases while trialling, while paid up, and through the grace days after a paid period ends.
create or replace function public.clinic_accepting(p_partner_id uuid)
returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (
    select 1 from public.partners p, public.clinic_billing_settings s
     where p.id = p_partner_id and p.active
       and ((p.subscription_status = 'trial' and p.trial_ends_at > now())
         or (p.subscription_status = 'active'
             and (p.paid_through is null or p.paid_through + make_interval(days => s.grace_days) > now()))
         or (p.subscription_status = 'past_due' and p.grace_ends_at > now()))
  )
$$;

-- The owner's manual path (docs/launch/clinic-onboarding.md) keeps working. A manual change is an override with no
-- end date, so it clears the period; 'past_due' may be set by hand too. A trial can still never be set (PT006).
create or replace function public.admin_partner_set_subscription(
  p_partner_id uuid, p_tier text, p_monthly_price_inr integer, p_status text default 'active'
)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  if p_tier not in ('solo_doctor', 'clinic', 'hospital') then
    raise exception 'partner_subscription_invalid_tier' using errcode = 'PT004';
  end if;
  if p_status not in ('trial', 'active', 'past_due', 'cancelled') then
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
         paid_through = null,
         grace_ends_at = case when p_status = 'past_due'
                              then now() + make_interval(days => (select s.grace_days from public.clinic_billing_settings s))
                              else null end,
         featured = (p_tier = 'hospital' and p_status = 'active')
   where id = p_partner_id;
  return found;
end $$;

-- ── settings ───────────────────────────────────────────────────────────────────────────────────
create or replace function public.admin_billing_settings_get()
returns table (
  default_monthly_price_inr integer, gst_rate_bp integer, sac_code text, invoice_prefix text, grace_days integer,
  tax_confirmed boolean
)
language sql stable security definer set search_path = '' as $$
  select s.default_monthly_price_inr, s.gst_rate_bp, s.sac_code, s.invoice_prefix, s.grace_days, s.tax_confirmed
    from public.clinic_billing_settings s
$$;

create or replace function public.admin_billing_settings_set(
  p_price integer, p_gst_rate_bp integer, p_sac_code text, p_invoice_prefix text, p_grace_days integer, p_tax_confirmed boolean
)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  update public.clinic_billing_settings
     set default_monthly_price_inr = p_price, gst_rate_bp = p_gst_rate_bp, sac_code = p_sac_code,
         invoice_prefix = p_invoice_prefix, grace_days = p_grace_days, tax_confirmed = p_tax_confirmed,
         updated_at = now();
  return true;
end $$;

-- ── invoices ───────────────────────────────────────────────────────────────────────────────────
-- Creates an invoice for a partner. The price is the partner's own monthly price if one was set, otherwise the default;
-- GST is ADDED to it using the rate in settings (a placeholder until the accountant confirms: see tax_confirmed).
-- The number is "<prefix>/<financial year>/<5-digit counter>", gap-free because the counter row is locked.
create or replace function public.admin_invoice_create(
  p_partner_id uuid, p_months integer, p_created_by uuid, p_buyer_name text default null, p_buyer_gstin text default null
)
returns table (
  o_id uuid, o_invoice_number text, o_total_paise integer
)
language plpgsql security definer set search_path = '' as $$
declare
  s record;
  p record;
  v_today date := public.ist_today();
  v_fy text;
  v_series text;
  v_no integer;
  v_base integer;
  v_gst integer;
  v_id uuid;
  v_number text;
begin
  if p_months is null or p_months < 1 or p_months > 12 then
    raise exception 'invoice_invalid_months' using errcode = 'BL001';
  end if;
  select * into p from public.partners x where x.id = p_partner_id;
  if not found then
    raise exception 'invoice_partner_not_found' using errcode = 'BL002';
  end if;
  select * into s from public.clinic_billing_settings;
  -- Indian financial year: April to March, written like 2026-27.
  v_fy := case when extract(month from v_today) >= 4
               then extract(year from v_today)::int || '-' || lpad(((extract(year from v_today)::int + 1) % 100)::text, 2, '0')
               else (extract(year from v_today)::int - 1) || '-' || lpad((extract(year from v_today)::int % 100)::text, 2, '0') end;
  v_series := s.invoice_prefix || '/' || v_fy;
  insert into public.clinic_invoice_counters as c (series, last_no) values (v_series, 1)
  on conflict (series) do update set last_no = c.last_no + 1
  returning c.last_no into v_no;
  v_base := coalesce(p.monthly_price_inr, s.default_monthly_price_inr) * 100 * p_months;
  v_gst := (v_base::bigint * s.gst_rate_bp / 10000)::int;   -- rounded down to the paisa; the accountant confirms rounding
  v_number := v_series || '/' || lpad(v_no::text, 5, '0');
  insert into public.clinic_invoices (
    partner_id, invoice_number, period_months, base_amount_paise, gst_rate_bp, gst_amount_paise, total_paise,
    sac_code, tax_confirmed, buyer_name, buyer_gstin, created_by
  ) values (
    p_partner_id, v_number, p_months, v_base, s.gst_rate_bp, v_gst, v_base + v_gst,
    s.sac_code, s.tax_confirmed, nullif(trim(p_buyer_name), ''), nullif(upper(trim(p_buyer_gstin)), ''), p_created_by
  ) returning clinic_invoices.id into v_id;
  return query select v_id, v_number, v_base + v_gst;
end $$;

create or replace function public.admin_invoice_list(p_partner_id uuid default null, p_limit integer default 200)
returns table (
  id uuid, partner_id uuid, partner_code text, invoice_number text, period_months integer, base_amount_paise integer,
  gst_rate_bp integer, gst_amount_paise integer, total_paise integer, currency text, sac_code text, tax_confirmed boolean,
  buyer_name text, buyer_gstin text, status text, created_at timestamptz,
  paid_at timestamptz, payment_provider text, provider_payment_id text, refunded_paise integer
)
language sql stable security definer set search_path = '' as $$
  select i.id, i.partner_id, p.code, i.invoice_number, i.period_months, i.base_amount_paise, i.gst_rate_bp,
         i.gst_amount_paise, i.total_paise, i.currency, i.sac_code, i.tax_confirmed, i.buyer_name, i.buyer_gstin, i.status,
         i.created_at, i.paid_at, pay.provider, pay.provider_payment_id,
         coalesce((select sum(r.amount_paise) from public.clinic_invoice_refunds r where r.payment_id = pay.id), 0)::int
    from public.clinic_invoices i
    join public.partners p on p.id = i.partner_id
    left join public.clinic_invoice_payments pay on pay.invoice_id = i.id
   where p_partner_id is null or i.partner_id = p_partner_id
   order by i.created_at desc
   limit greatest(1, least(coalesce(p_limit, 200), 1000))
$$;

-- One invoice by id, in the same shape as the list.
create or replace function public.admin_invoice_get(p_invoice_id uuid)
returns table (
  id uuid, partner_id uuid, partner_code text, invoice_number text, period_months integer, base_amount_paise integer,
  gst_rate_bp integer, gst_amount_paise integer, total_paise integer, currency text, sac_code text, tax_confirmed boolean,
  buyer_name text, buyer_gstin text, status text, created_at timestamptz,
  paid_at timestamptz, payment_provider text, provider_payment_id text, refunded_paise integer
)
language sql stable security definer set search_path = '' as $$
  select i.id, i.partner_id, p.code, i.invoice_number, i.period_months, i.base_amount_paise, i.gst_rate_bp,
         i.gst_amount_paise, i.total_paise, i.currency, i.sac_code, i.tax_confirmed, i.buyer_name, i.buyer_gstin, i.status,
         i.created_at, i.paid_at, pay.provider, pay.provider_payment_id,
         coalesce((select sum(r.amount_paise) from public.clinic_invoice_refunds r where r.payment_id = pay.id), 0)::int
    from public.clinic_invoices i
    join public.partners p on p.id = i.partner_id
    left join public.clinic_invoice_payments pay on pay.invoice_id = i.id
   where i.id = p_invoice_id
$$;

create or replace function public.admin_invoice_void(p_invoice_id uuid)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  update public.clinic_invoices set status = 'void' where id = p_invoice_id and status = 'issued';
  return found;
end $$;

-- ── payments ───────────────────────────────────────────────────────────────────────────────────
-- Applies one payment to one invoice, once per provider payment id. The amount must equal the invoice total in INR
-- (a mismatch changes nothing). The partner becomes `active` and `paid_through` moves forward by the invoice's months,
-- starting from the later of now, the current paid period and the end of a running trial (a clinic that pays early
-- loses none of its free days).
create or replace function public.billing_payment_apply(
  p_invoice_id uuid, p_provider text, p_provider_payment_id text, p_amount_paise integer, p_currency text
)
returns table (o_partner uuid, o_new boolean, o_paid_through timestamptz, o_invoice_number text)
language plpgsql security definer set search_path = '' as $$
declare
  inv record;
  pr record;
  v_base timestamptz;
  v_through timestamptz;
begin
  select * into inv from public.clinic_invoices i where i.id = p_invoice_id for update;
  if not found then
    raise exception 'invoice_not_found' using errcode = 'BL003';
  end if;
  if exists (select 1 from public.clinic_invoice_payments x where x.provider = p_provider and x.provider_payment_id = p_provider_payment_id) then
    select p.paid_through into v_through from public.partners p where p.id = inv.partner_id;
    return query select inv.partner_id, false, v_through, inv.invoice_number;
    return;
  end if;
  if inv.status = 'void' then
    raise exception 'invoice_void' using errcode = 'BL004';
  end if;
  if inv.status <> 'issued' then
    raise exception 'invoice_already_paid' using errcode = 'BL005';
  end if;
  if p_amount_paise <> inv.total_paise then
    raise exception 'amount_mismatch' using errcode = 'BL006';
  end if;
  if p_currency <> inv.currency then
    raise exception 'currency_mismatch' using errcode = 'BL007';
  end if;
  insert into public.clinic_invoice_payments (invoice_id, partner_id, provider, provider_payment_id, amount_paise, currency)
  values (inv.id, inv.partner_id, p_provider, p_provider_payment_id, p_amount_paise, p_currency);
  update public.clinic_invoices set status = 'paid', paid_at = now() where id = inv.id;
  select * into pr from public.partners p where p.id = inv.partner_id for update;
  v_base := greatest(now(), coalesce(pr.paid_through, now()),
                     case when pr.subscription_status = 'trial' then coalesce(pr.trial_ends_at, now()) else now() end);
  v_through := v_base + make_interval(months => inv.period_months);
  update public.partners
     set subscription_status = 'active', paid_through = v_through, grace_ends_at = null, trial_ends_at = null,
         featured = (subscription_tier = 'hospital')
   where id = inv.partner_id;
  return query select inv.partner_id, true, v_through, inv.invoice_number;
end $$;

-- Applies one refund, once per provider refund id. Returns no row for a payment we do not know. A refund that covers the
-- whole payment marks the invoice refunded and takes its months back off `paid_through`; a partial refund only records it
-- (the owner decides what a part-refund means for the period).
create or replace function public.billing_refund_apply(p_provider text, p_provider_payment_id text, p_refund_id text, p_amount_paise integer)
returns table (o_partner uuid, o_new boolean, o_full boolean)
language plpgsql security definer set search_path = '' as $$
declare
  pay record;
  inv record;
  v_total integer;
  v_inserted integer;
begin
  select * into pay from public.clinic_invoice_payments x
   where x.provider = p_provider and x.provider_payment_id = p_provider_payment_id for update;
  if not found then
    return;
  end if;
  select * into inv from public.clinic_invoices i where i.id = pay.invoice_id for update;
  insert into public.clinic_invoice_refunds (payment_id, provider_refund_id, amount_paise)
  values (pay.id, p_refund_id, p_amount_paise) on conflict (provider_refund_id) do nothing;
  get diagnostics v_inserted = row_count;
  select coalesce(sum(r.amount_paise), 0) into v_total from public.clinic_invoice_refunds r where r.payment_id = pay.id;
  if v_inserted = 0 then
    return query select pay.partner_id, false, v_total >= pay.amount_paise;
    return;
  end if;
  if v_total >= pay.amount_paise then
    update public.clinic_invoices set status = 'refunded' where id = inv.id;
    update public.partners
       set paid_through = case when paid_through is null then null else paid_through - make_interval(months => inv.period_months) end
     where id = pay.partner_id;
    perform public.admin_billing_sweep();
    return query select pay.partner_id, true, true;
  else
    update public.clinic_invoices set status = 'partially_refunded' where id = inv.id;
    return query select pay.partner_id, true, false;
  end if;
end $$;

-- Moves lapsed plans along: active past its period -> past_due (with a grace end); past_due past its grace -> cancelled.
-- Safe to run any number of times. Returns how many partners moved each way.
create or replace function public.admin_billing_sweep()
returns table (o_past_due integer, o_cancelled integer)
language plpgsql security definer set search_path = '' as $$
declare
  v_grace integer;
  a integer;
  b integer;
begin
  select s.grace_days into v_grace from public.clinic_billing_settings s;
  update public.partners
     set subscription_status = 'past_due', grace_ends_at = paid_through + make_interval(days => v_grace), featured = false
   where subscription_status = 'active' and paid_through is not null and paid_through <= now();
  get diagnostics a = row_count;
  update public.partners
     set subscription_status = 'cancelled', featured = false
   where subscription_status = 'past_due' and grace_ends_at is not null and grace_ends_at <= now();
  get diagnostics b = row_count;
  return query select a, b;
end $$;

create or replace function public.billing_event_record(p_event_id text, p_event_type text, p_ref_id text)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  insert into public.clinic_billing_events (event_id, event_type, ref_id) values (p_event_id, p_event_type, p_ref_id)
  on conflict (event_id) do nothing;
  return found;
end $$;

-- ── what a clinic member reads about its own plan (as themselves) ──────────────────────────────
create or replace function public.clinic_billing_plan(p_partner_id uuid)
returns table (
  monthly_price_inr integer, paid_through timestamptz, grace_ends_at timestamptz, grace_days integer,
  gst_rate_bp integer, tax_confirmed boolean
)
language sql stable security definer set search_path = '' as $$
  select coalesce(p.monthly_price_inr, s.default_monthly_price_inr), p.paid_through, p.grace_ends_at, s.grace_days,
         s.gst_rate_bp, s.tax_confirmed
    from public.partners p, public.clinic_billing_settings s
   where p.id = p_partner_id and public.clinic_is_member(p_partner_id)
$$;

create or replace function public.clinic_billing_invoices(p_partner_id uuid)
returns table (
  id uuid, invoice_number text, period_months integer, base_amount_paise integer, gst_rate_bp integer,
  gst_amount_paise integer, total_paise integer, status text, created_at timestamptz, paid_at timestamptz
)
language sql stable security definer set search_path = '' as $$
  select i.id, i.invoice_number, i.period_months, i.base_amount_paise, i.gst_rate_bp, i.gst_amount_paise, i.total_paise,
         i.status, i.created_at, i.paid_at
    from public.clinic_invoices i
   where i.partner_id = p_partner_id and public.clinic_is_member(p_partner_id) and i.status <> 'void'
   order by i.created_at desc
   limit 12
$$;

revoke all on function
  public.clinic_accepting(uuid), public.admin_partner_set_subscription(uuid, text, integer, text),
  public.admin_billing_settings_get(), public.admin_billing_settings_set(integer, integer, text, text, integer, boolean),
  public.admin_invoice_create(uuid, integer, uuid, text, text), public.admin_invoice_list(uuid, integer),
  public.admin_invoice_get(uuid),
  public.admin_invoice_void(uuid),
  public.billing_payment_apply(uuid, text, text, integer, text), public.billing_refund_apply(text, text, text, integer),
  public.admin_billing_sweep(), public.billing_event_record(text, text, text),
  public.billing_play_apply(uuid, text, text, text, text, timestamptz, boolean, boolean, boolean),
  public.billing_play_partner(text),
  public.clinic_billing_plan(uuid), public.clinic_billing_invoices(uuid)
  from public, anon, authenticated, service_role;
grant execute on function
  public.admin_partner_set_subscription(uuid, text, integer, text),
  public.admin_billing_settings_get(), public.admin_billing_settings_set(integer, integer, text, text, integer, boolean),
  public.admin_invoice_create(uuid, integer, uuid, text, text), public.admin_invoice_list(uuid, integer),
  public.admin_invoice_get(uuid),
  public.admin_invoice_void(uuid),
  public.billing_payment_apply(uuid, text, text, integer, text), public.billing_refund_apply(text, text, text, integer),
  public.admin_billing_sweep(), public.billing_event_record(text, text, text),
  public.billing_play_apply(uuid, text, text, text, text, timestamptz, boolean, boolean, boolean),
  public.billing_play_partner(text)
  to app_system;
grant execute on function public.clinic_billing_plan(uuid), public.clinic_billing_invoices(uuid) to authenticated;
-- clinic_accepting stays an internal helper (called from inside other functions), as before.
