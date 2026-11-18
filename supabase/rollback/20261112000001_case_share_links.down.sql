-- Reverses 20261112000001_case_share_links.sql. Every link and rating is dropped; a shared link stops working at once.
drop function if exists public.case_share_feedback_list();
drop function if exists public.case_share_feedback_submit(text, text, text);
drop function if exists public.case_share_resolve(text);
drop function if exists public.case_share_revoke(uuid);
drop function if exists public.case_share_list();
drop function if exists public.case_share_create(uuid, uuid, integer, integer, text);
drop table if exists public.case_share_feedback;
drop table if exists public.case_share_links;
