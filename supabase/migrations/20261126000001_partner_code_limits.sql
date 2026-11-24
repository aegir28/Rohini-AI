-- Partner-code abuse limits (QA P1-2b): an optional redemption cap and an optional expiry on each partner
-- code, so one leaked code cannot fund unlimited throwaway accounts.
--   * partners.max_redemptions: null = no cap (today's behaviour). A positive number = at most that many accounts.
--   * partners.expires_at: null = never expires (today's behaviour).
-- Existing codes keep both columns null, so nothing changes until an administrator sets a limit.
-- A capped, expired or exhausted code answers exactly like an unknown one (`partner_code_invalid`, no oracle).
-- Additive: two nullable columns, two functions replaced in place (same signatures), one function added.
-- NOT applied by this change: the founder applies it, after a backup, in the order in docs/deployment.md.
-- Rollback: supabase/rollback/20261126000001_partner_code_limits.down.sql.

alter table public.partners
  add column max_redemptions integer check (max_redemptions is null or max_redemptions between 1 and 1000000),
  add column expires_at timestamptz;

create or replace function public.partner_code_check(p_owner uuid, p_code text)
returns table (label text, bonus_credits integer)
language plpgsql stable security definer set search_path = '' as $$
begin
  if exists (select 1 from public.partner_redemptions r where r.owner_user_id = p_owner) then
    return;
  end if;
  return query
    select p.label, p.bonus_credits from public.partners p
     where p.code = upper(trim(p_code)) and p.active
       and (p.expires_at is null or p.expires_at > now())
       and (p.max_redemptions is null
            or (select count(*) from public.partner_redemptions r where r.partner_id = p.id) < p.max_redemptions);
end $$;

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
  -- Lock the partner row so two accounts redeeming the last slot at once cannot both pass the cap.
  select * into v_partner from public.partners p
   where p.code = upper(trim(p_code)) and p.active and (p.expires_at is null or p.expires_at > now())
   for update;
  if not found then
    raise exception 'partner_code_invalid' using errcode = 'PT002';
  end if;
  if v_partner.max_redemptions is not null
     and (select count(*) from public.partner_redemptions r where r.partner_id = v_partner.id) >= v_partner.max_redemptions then
    raise exception 'partner_code_invalid' using errcode = 'PT002';
  end if;
  insert into public.partner_redemptions (owner_user_id, partner_id, code) values (p_owner, v_partner.id, v_partner.code);
  if v_partner.bonus_credits > 0 then
    perform public.credits_apply(p_owner, v_partner.bonus_credits, 'partner_bonus', 'partner:' || p_owner::text, v_partner.code);
  end if;
  return query select v_partner.label, v_partner.bonus_credits;
end $$;

-- Set or clear the limits (null clears). Returns false when the partner does not exist.
create or replace function public.admin_partner_set_limits(p_id uuid, p_max_redemptions integer, p_expires_at timestamptz)
returns boolean
language plpgsql security definer set search_path = '' as $$
begin
  update public.partners set max_redemptions = p_max_redemptions, expires_at = p_expires_at where id = p_id;
  return found;
end $$;

revoke all on function public.admin_partner_set_limits(uuid, integer, timestamptz) from public, anon, authenticated, service_role;
grant execute on function public.admin_partner_set_limits(uuid, integer, timestamptz) to app_system;
