-- Visit Flow v2, part 1: roles, invites, notices, audit. Run against a local database with migrations applied; it ends in a
-- deliberate exception so nothing is kept.
do $$
declare
  owner_u uuid; doc_u uuid; staff_u uuid; stranger uuid; part uuid; inv uuid; r record; n integer; nid uuid;
begin
  insert into auth.users (id, email) values (gen_random_uuid(), 'owner@example.com') returning id into owner_u;
  insert into auth.users (id, email) values (gen_random_uuid(), 'doc@example.com') returning id into doc_u;
  insert into auth.users (id, email) values (gen_random_uuid(), 'staff@example.com') returning id into staff_u;
  insert into auth.users (id, email) values (gen_random_uuid(), 'stranger@example.com') returning id into stranger;
  select c.id into part from public.admin_partner_create('ROLES1', 'Roles Clinic', 0, owner_u, 'clinic', 'Indore', 22.7, 75.8, null, '+919800011144', null, 'clinic', 30) c;
  assert public.admin_partner_member_add(part, 'owner@example.com');

  -- an existing-style member is an owner
  perform set_config('request.jwt.claim.sub', owner_u::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_my_roles() where partner_id = part and role = 'owner'; assert n = 1, 'member added the old way is an owner';

  -- invite: owner only; the answer is the same whether or not the email has an account
  inv := public.clinic_member_invite(part, ' Staff@Example.com ', 'staff'); assert inv is not null;
  assert public.clinic_member_invite(part, 'nobody-yet@example.com', 'doctor') is not null, 'an address with no account gets a pending invite too';
  begin perform public.clinic_member_invite(part, 'bad', 'staff'); raise exception 'bad email';
  exception when others then if sqlerrm !~ 'invite_invalid' then raise; end if; end;
  begin perform public.clinic_member_invite(part, 'x@example.com', 'admin'); raise exception 'bad role';
  exception when others then if sqlerrm !~ 'invite_invalid' then raise; end if; end;
  select count(*) into n from public.clinic_invites_list(part); assert n = 2;
  reset role;

  perform set_config('request.jwt.claim.sub', stranger::text, true);
  set local role authenticated;
  assert public.clinic_member_invite(part, 'a@example.com', 'staff') is null, 'a non-member learns nothing';
  select count(*) into n from public.clinic_invites_list(part); assert n = 0;
  select count(*) into n from public.clinic_my_invites(); assert n = 0, 'an invite for another address is not visible';
  assert public.clinic_invite_respond(inv, true) = false, 'cannot accept an invite meant for another address';
  reset role;

  -- the invited person accepts
  perform set_config('request.jwt.claim.sub', staff_u::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_my_invites() where clinic_label = 'Roles Clinic' and role = 'staff'; assert n = 1;
  assert public.clinic_invite_respond(inv, true);
  assert public.clinic_invite_respond(inv, true) = false, 'an invite is used once';
  select count(*) into n from public.clinic_my_roles() where partner_id = part and role = 'staff'; assert n = 1;
  -- staff cannot manage members
  begin perform public.clinic_member_invite(part, 'a@example.com', 'staff'); raise exception 'staff cannot invite';
  exception when others then if sqlerrm !~ 'clinic_owner_required' then raise; end if; end;
  select count(*) into n from public.clinic_members_list(part); assert n = 0, 'staff cannot list members';
  assert public.clinic_member_set_role(part, owner_u, 'staff') = false, 'staff cannot change roles';
  assert public.clinic_member_remove(part, owner_u) = false, 'staff cannot remove members';
  reset role;

  perform set_config('request.jwt.claim.sub', owner_u::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_members_list(part); assert n = 2;
  assert public.clinic_member_set_role(part, staff_u, 'doctor');
  select count(*) into n from public.clinic_my_roles(); assert n = 1;
  -- the last owner cannot step down or be removed
  begin perform public.clinic_member_set_role(part, owner_u, 'staff'); raise exception 'last owner';
  exception when others then if sqlerrm !~ 'clinic_last_owner' then raise; end if; end;
  begin perform public.clinic_member_remove(part, owner_u); raise exception 'last owner';
  exception when others then if sqlerrm !~ 'clinic_last_owner' then raise; end if; end;
  assert public.clinic_invite_revoke(part, (select i.id from public.clinic_invites_list(part) i limit 1));
  assert public.clinic_member_remove(part, staff_u);
  reset role;
  select count(*) into n from public.partner_members where partner_id = part; assert n = 1;
  raise notice 'ROLES + INVITES OK';

  -- audit: content-free and append-only
  select count(*) into n from public.visit_audit where partner_id = part and action in ('member_invited', 'invite_accepted', 'member_role_set', 'member_removed'); assert n >= 4;
  begin update public.visit_audit set action = 'tampered' where partner_id = part; raise exception 'must not update';
  exception when others then if sqlerrm !~ 'append-only' then raise; end if; end;
  begin delete from public.visit_audit where partner_id = part; raise exception 'must not delete';
  exception when others then if sqlerrm !~ 'append-only' then raise; end if; end;
  raise notice 'AUDIT OK';

  -- notices: own only, read state, unread count, filter by audience
  perform public.visit_notice_emit(doc_u, 'patient', null, 'confirmed', 'Appointment confirmed', 'Roles Clinic confirmed your request.', 'booking', gen_random_uuid());
  perform public.visit_notice_emit(doc_u, 'patient', null, 'expired', 'Request expired', 'No answer came in time.', 'booking', gen_random_uuid());
  perform public.visit_notice_members(part, null, 'new_request', 'New appointment request', 'A patient asked for a time.', gen_random_uuid());
  begin perform public.visit_notice_emit(doc_u, 'patient', null, 'surprise', 't', 'b', 'booking', null); raise exception 'unknown type';
  exception when check_violation then null; end;
  perform set_config('request.jwt.claim.sub', doc_u::text, true);
  set local role authenticated;
  assert public.notices_unread_count() = 2;
  select count(*) into n from public.notices_list(); assert n = 2;
  select id into nid from public.notices_list('patient', true, 1) ; assert nid is not null;
  assert public.notices_mark_read(array[nid]) = 1;
  assert public.notices_mark_read(array[nid]) = 0, 'already read';
  assert public.notices_unread_count() = 1;
  select count(*) into n from public.notices_list(null, true); assert n = 1;
  reset role;
  perform set_config('request.jwt.claim.sub', stranger::text, true);
  set local role authenticated;
  assert public.notices_unread_count() = 0 and public.notices_mark_all_read() = 0, 'nobody sees or marks another person''s notices';
  select count(*) into n from public.notices_list(); assert n = 0;
  reset role;
  perform set_config('request.jwt.claim.sub', owner_u::text, true);
  set local role authenticated;
  select count(*) into n from public.notices_list('clinic'); assert n = 1, 'a member gets the clinic notice';
  assert public.notices_mark_all_read('clinic') = 1;
  reset role;
  select count(*) into n from public.notices_push_pending(); assert n >= 3, 'unsent recent notices are listed for the push sweep';
  assert public.notices_mark_pushed(array(select id from public.notices_push_pending())) >= 3;
  select count(*) into n from public.notices_push_pending(); assert n = 0, 'pushed once';
  raise notice 'NOTICES OK';

  -- privileges: helpers and system functions are not reachable by signed-in users; tables have no direct grants
  select count(*) into n from information_schema.routine_privileges
   where routine_name in ('visit_audit_add', 'visit_notice_emit', 'visit_notice_members', 'clinic_member_role', 'notices_push_pending', 'notices_mark_pushed', 'notices_purge')
     and grantee in ('authenticated', 'anon', 'public');
  assert n = 0, 'internal and system functions are closed to clients';
  select count(*) into n from information_schema.role_table_grants
   where table_name in ('notices', 'partner_invites', 'visit_audit') and grantee in ('authenticated', 'anon', 'public');
  assert n = 0, 'no direct table grants';
  select count(*) into n from pg_class c join pg_namespace s on s.oid = c.relnamespace
   where s.nspname = 'public' and c.relname in ('notices', 'partner_invites', 'visit_audit') and c.relrowsecurity and c.relforcerowsecurity;
  assert n = 3, 'row level security is on and forced';
  raise notice 'ALL ROLES/NOTICES ASSERTIONS PASSED';
  raise exception 'rollback the test data' using errcode = 'P0001';
end $$;
