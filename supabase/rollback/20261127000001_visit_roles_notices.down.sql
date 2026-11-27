-- Undo 20261127000001_visit_roles_notices.sql. Drops every notice, every pending invite and the visit audit trail; members lose
-- their role (all become equal again). Run the later rollbacks first.
drop function if exists public.notices_purge(integer);
drop function if exists public.notices_mark_pushed(uuid[]);
drop function if exists public.notices_push_pending(integer);
drop function if exists public.notices_mark_all_read(text);
drop function if exists public.notices_mark_read(uuid[]);
drop function if exists public.notices_unread_count(text);
drop function if exists public.notices_list(text, boolean, integer, timestamptz);
drop function if exists public.visit_notice_members(uuid, uuid, text, text, text, uuid);
drop function if exists public.visit_notice_emit(uuid, text, uuid, text, text, text, text, uuid);
drop table if exists public.notices;
drop function if exists public.clinic_my_roles();
drop function if exists public.clinic_member_remove(uuid, uuid);
drop function if exists public.clinic_member_set_role(uuid, uuid, text);
drop function if exists public.clinic_members_list(uuid);
drop function if exists public.clinic_invite_respond(uuid, boolean);
drop function if exists public.clinic_my_invites();
drop function if exists public.clinic_invite_revoke(uuid, uuid);
drop function if exists public.clinic_invites_list(uuid);
drop function if exists public.clinic_member_invite(uuid, text, text);
drop table if exists public.partner_invites;
drop function if exists public.clinic_member_role(uuid);
alter table public.partner_members drop column if exists role;
drop function if exists public.visit_audit_add(uuid, uuid, text, text, uuid, text);
drop table if exists public.visit_audit;
drop function if exists app_private.visit_audit_is_append_only();
