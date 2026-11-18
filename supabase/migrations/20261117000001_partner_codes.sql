-- Partner/referral codes: the business layer for hospital and clinic tie-ups. A partner hands out one short
-- code; a patient who enters it once gets a bonus credit, and the partner never sees who redeemed it, only an
-- aggregate count. This gives a hospital a reason to tell patients about the app (their patients get a free
-- report) and gives the product owner a number ("N patients signed up via Apollo") to put in front of the next
-- hospital.
--   * partners: one row per code. Written only by the admin-gated functions below.
--   * partner_redemptions: one row per account, ever (the primary key is owner_user_id, so an account can
--     redeem at most one code, ever). No name, phone or email is stored here; the owner id is the account's
--     own id, already visible to that account everywhere else.
-- Additive only, plus one check constraint widened on an existing table (credit_ledger.reason gains
-- 'partner_bonus'). Rollback: supabase/rollback/20261117000001_partner_codes.down.sql.

create table public.partners (
  id             uuid primary key default gen_random_uuid(),
  code           text not null unique check (code = upper(code) and code ~ '^[A-Z0-9]{4,24}$'),
  label          text not null check (char_length(label) between 1 and 120),
  bonus_credits  integer not null default 1 check (bonus_credits between 0 and 20),
  active         boolean not null default true,
  created_at     timestamptz not null default now(),
  created_by     uuid references auth.users (id) on delete set null
);

create table public.partner_redemptions (
  owner_user_id uuid primary key references auth.users (id) on delete cascade,
  partner_id    uuid not null references public.partners (id),
  code          text not null,
  created_at    timestamptz not null default now()
);
create index partner_redemptions_partner_idx on public.partner_redemptions (partner_id);

alter table public.partners enable row level security;
alter table public.partners force row level security;
alter table public.partner_redemptions enable row level security;
alter table public.partner_redemptions force row level security;
revoke all on public.partners, public.partner_redemptions from public, anon, authenticated, service_role;

alter table public.credit_ledger drop constraint credit_ledger_reason_check;
alter table public.credit_ledger add constraint credit_ledger_reason_check
  check (reason in ('signup', 'purchase', 'analysis', 'refund', 'admin_grant', 'admin_adjust', 'partner_bonus'));

-- ── the account's own path: check a code, then redeem it ───────────────────────────────────────
-- What a code would give, without redeeming it. Null for an unknown, inactive, or already-used-by-this-owner
-- code (no oracle: the caller cannot tell which).
create or replace function public.partner_code_check(p_owner uuid, p_code text)
returns table (label text, bonus_credits integer)
language plpgsql stable security definer set search_path = '' as $$
begin
  if exists (select 1 from public.partner_redemptions r where r.owner_user_id = p_owner) then
    return;
  end if;
  return query
    select p.label, p.bonus_credits from public.partners p
     where p.code = upper(trim(p_code)) and p.active;
end $$;

-- Redeems a code for an owner who has never redeemed one before, granting its bonus credits once. Raises
-- `partner_already_used` (PT001) when this owner already redeemed a code (any code), and `partner_code_invalid`
-- (PT002) for an unknown or inactive one. Idempotent on retry of the SAME code by the SAME owner (the credit
-- grant's ref is the owner id, so a repeat is a no-op, not a second grant).
create or replace function public.partner_redeem(p_owner uuid, p_code text)
returns table (label text, bonus_credits integer)
language plpgsql security definer set search_path = '' as $$
declare
  v_partner public.partners%rowtype;
begin
  perform pg_advisory_xact_lock(hashtextextended('partner_redeem:' || p_owner::text, 0));
  if exists (select 1 from public.partner_redemptions r where r.owner_user_id = p_owner) then
    raise exception 'partner_already_used' using errcode = 'PT001';
  end if;
  select * into v_partner from public.partners p where p.code = upper(trim(p_code)) and p.active;
  if not found then
    raise exception 'partner_code_invalid' using errcode = 'PT002';
  end if;
  insert into public.partner_redemptions (owner_user_id, partner_id, code) values (p_owner, v_partner.id, v_partner.code);
  if v_partner.bonus_credits > 0 then
    perform public.credits_apply(p_owner, v_partner.bonus_credits, 'partner_bonus', 'partner:' || p_owner::text, v_partner.code);
  end if;
  return query select v_partner.label, v_partner.bonus_credits;
end $$;

-- ── administration: aggregate-only, no owner identifiers ───────────────────────────────────────
create or replace function public.admin_partner_create(p_code text, p_label text, p_bonus_credits integer, p_created_by uuid)
returns table (id uuid, code text, label text, bonus_credits integer, active boolean, created_at timestamptz, redemptions bigint)
language sql security definer set search_path = '' as $$
  insert into public.partners (code, label, bonus_credits, created_by)
  values (upper(trim(p_code)), p_label, p_bonus_credits, p_created_by)
  returning id, code, label, bonus_credits, active, created_at, 0::bigint
$$;

create or replace function public.admin_partner_set_active(p_id uuid, p_active boolean)
returns boolean
language sql security definer set search_path = '' as $$
  update public.partners set active = p_active where id = p_id returning active
$$;

-- One row per partner with how many accounts have redeemed it so far (a count, never which accounts).
create or replace function public.admin_partner_list()
returns table (
  id uuid, code text, label text, bonus_credits integer, active boolean, created_at timestamptz, redemptions bigint
)
language sql stable security definer set search_path = '' as $$
  select p.id, p.code, p.label, p.bonus_credits, p.active, p.created_at,
         count(r.owner_user_id) as redemptions
    from public.partners p
    left join public.partner_redemptions r on r.partner_id = p.id
   group by p.id
   order by p.created_at desc
$$;

revoke all on function public.partner_code_check(uuid, text), public.partner_redeem(uuid, text),
  public.admin_partner_create(text, text, integer, uuid), public.admin_partner_set_active(uuid, boolean),
  public.admin_partner_list()
  from public, anon, authenticated, service_role;
grant execute on function public.partner_code_check(uuid, text), public.partner_redeem(uuid, text),
  public.admin_partner_create(text, text, integer, uuid), public.admin_partner_set_active(uuid, boolean),
  public.admin_partner_list()
  to app_system;
