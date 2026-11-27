create table if not exists conc_results (who int, outcome text);
truncate conc_results;
insert into auth.users (id, email) select md5('u'||i)::uuid, 'c'||i||'@example.com' from generate_series(0,39) i on conflict do nothing;
do $$ declare ow uuid; part uuid; begin
  select id into ow from auth.users where email='c0@example.com';
  delete from public.partners where code='CONC1';
  select c.id into part from public.admin_partner_create('CONC1','Concurrent Clinic',0,ow,'clinic','Indore',22.7,75.8,null,'+919800011199',null,'clinic',30) c;
  insert into public.partner_members(partner_id,user_id,role) values (part, ow,'owner');
  perform public.visit_audit_add(null,null,'test_setup',null,null);
  insert into public.clinic_availability(partner_id,weekday,start_time,end_time) select part,d,'10:00','11:00' from generate_series(0,6) d;
  insert into public.clinic_booking_settings(partner_id,slot_minutes,capacity,horizon_days,min_notice_minutes) values (part,30,2,14,0);
end $$;
create or replace function conc_try(i int) returns void language plpgsql as $$
declare s timestamptz := ((public.ist_today()+1 + time '10:00') at time zone 'Asia/Kolkata');
begin
  perform set_config('request.jwt.claim.sub', md5('u'||i)::text::uuid::text, false);
  begin
    perform public.visit_request('CONC1', s, true,'v2',false,false,30,'N',30,'female','self',null);
    insert into conc_results values (i,'ok');
  exception when others then insert into conc_results values (i, sqlerrm); end;
end $$;
