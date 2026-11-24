-- Undo 20261126000001_partner_code_limits.sql. Restores the previous partner_code_check / partner_redeem bodies
-- (no cap, no expiry) and drops the two columns. Limits already set are lost; note them first if you need them.
drop function if exists public.admin_partner_set_limits(uuid, integer, timestamptz);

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

alter table public.partners drop column if exists expires_at;
alter table public.partners drop column if exists max_redemptions;
