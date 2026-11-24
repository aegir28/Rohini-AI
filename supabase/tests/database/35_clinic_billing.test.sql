-- Run against a local database with migrations applied; it ends in a deliberate exception so nothing is kept.
do $$
declare
  doc uuid; stranger uuid; part uuid; inv record; inv2 record; inv3 record; r record; n integer; v_pt timestamptz; v_trial timestamptz;
  v_total integer;
begin
  insert into auth.users (id, email) values (gen_random_uuid(), 'doctor@example.com') returning id into doc;
  insert into auth.users (id, email) values (gen_random_uuid(), 'stranger@example.com') returning id into stranger;
  select c.id into part from public.admin_partner_create('BILL1', 'Billing Clinic', 0, doc, 'clinic', 'Indore', 22.7, 75.8, null, '+919800011144', null, 'clinic', 30) c;
  assert public.admin_partner_member_add(part, 'doctor@example.com');
  select p.trial_ends_at into v_trial from public.partners p where p.id = part;

  -- settings: placeholders, tax NOT confirmed
  select * into r from public.admin_billing_settings_get();
  assert r.default_monthly_price_inr = 1999 and r.tax_confirmed = false and r.sac_code = 'TO_CONFIRM', 'placeholders, unconfirmed';

  -- the one-time trial: nothing can put a partner back on it
  begin perform public.admin_partner_set_subscription(part, 'clinic', 1999, 'trial'); raise exception 'trial again';
  exception when others then if sqlerrm !~ 'partner_trial_already_used' then raise; end if; end;
  update public.partners set subscription_status = 'cancelled' where id = part;
  begin update public.partners set subscription_status = 'trial' where id = part; raise exception 'trial via update';
  exception when others then if sqlerrm !~ 'partner_trial_already_used' then raise; end if; end;
  raise notice 'TRIAL ONCE OK';

  -- A second clinic, still on its trial, accepts; an invoice carries price + GST (placeholders) and a gap-free number
  select c.id into part from public.admin_partner_create('BILL2', 'Billing Clinic Two', 0, doc, 'clinic', 'Indore', 22.7, 75.8, null, '+919800011155', null, 'clinic', 30) c;
  assert public.admin_partner_member_add(part, 'doctor@example.com');
  select p.trial_ends_at into v_trial from public.partners p where p.id = part;
  assert public.clinic_accepting(part), 'trial accepts';
  select * into inv from public.admin_invoice_create(part, 1, doc, 'Billing Clinic Pvt Ltd', '23abcde1234f1z5');
  select * into inv2 from public.admin_invoice_create(part, 1, doc);
  assert inv.o_total_paise = 199900 + 35982, 'price + 18% placeholder, rounded down: ' || inv.o_total_paise;
  assert inv.o_invoice_number ~ '^RAI/20[0-9]{2}-[0-9]{2}/[0-9]{5}$', 'number format';
  assert substr(inv2.o_invoice_number, length(inv2.o_invoice_number) - 4)::int = substr(inv.o_invoice_number, length(inv.o_invoice_number) - 4)::int + 1, 'sequential';
  select * into r from public.admin_invoice_list(part) i where i.id = inv.o_id;
  assert r.buyer_gstin = '23ABCDE1234F1Z5' and r.tax_confirmed = false and r.status = 'issued' and r.sac_code = 'TO_CONFIRM';
  begin perform public.admin_invoice_create(part, 0, doc); raise exception 'months'; exception when others then if sqlerrm !~ 'invoice_invalid_months' then raise; end if; end;
  begin perform public.admin_invoice_create(gen_random_uuid(), 1, doc); raise exception 'partner'; exception when others then if sqlerrm !~ 'invoice_partner_not_found' then raise; end if; end;

  -- changing the price changes the next invoice, never an old one
  perform public.admin_billing_settings_set(2500, 1800, 'TO_CONFIRM', 'RAI', 7, false);
  select * into inv3 from public.admin_invoice_create(part, 1, doc);
  assert inv3.o_total_paise = 250000 + 45000, 'new default price applies to the new invoice';
  select * into r from public.admin_invoice_list(part) i where i.id = inv.o_id; assert r.total_paise = 235882, 'old invoice unchanged';
  perform public.admin_billing_settings_set(1999, 1800, 'TO_CONFIRM', 'RAI', 7, false);
  assert public.admin_invoice_void(inv3.o_id);

  -- payment link, then a payment: wrong amount refused, right amount activates and starts the period AFTER the trial
  assert public.admin_invoice_attach_link(inv.o_id, 'plink_TEST1', 'https://rzp.io/i/test1');
  assert not public.admin_invoice_attach_link(inv.o_id, 'plink_TEST2', 'https://rzp.io/i/test2'), 'one link per invoice';
  assert public.billing_invoice_by_link('plink_TEST1') = inv.o_id;
  begin perform public.billing_payment_apply(inv.o_id, 'razorpay', 'pay_T1', 100, 'INR'); raise exception 'amount'; exception when others then if sqlerrm !~ 'amount_mismatch' then raise; end if; end;
  begin perform public.billing_payment_apply(inv.o_id, 'razorpay', 'pay_T1', 235882, 'USD'); raise exception 'currency'; exception when others then if sqlerrm !~ 'currency_mismatch' then raise; end if; end;
  begin perform public.billing_payment_apply(inv3.o_id, 'razorpay', 'pay_V', 295000, 'INR'); raise exception 'void'; exception when others then if sqlerrm !~ 'invoice_void' then raise; end if; end;
  select * into r from public.billing_payment_apply(inv.o_id, 'razorpay', 'pay_T1', 235882, 'INR');
  assert r.o_new, 'first payment is new';
  select p.subscription_status, p.paid_through, p.trial_ends_at into r from public.partners p where p.id = part;
  assert r.subscription_status = 'active' and r.trial_ends_at is null, 'active';
  assert r.paid_through >= v_trial + interval '27 days', 'a month paid early starts after the free days';
  v_pt := r.paid_through;
  select * into r from public.billing_payment_apply(inv.o_id, 'razorpay', 'pay_T1', 235882, 'INR');
  assert not r.o_new, 'the same payment again changes nothing';
  select p.paid_through into r from public.partners p where p.id = part; assert r.paid_through = v_pt, 'period not extended twice';
  begin perform public.billing_payment_apply(inv.o_id, 'razorpay', 'pay_T2', 235882, 'INR'); raise exception 'twice'; exception when others then if sqlerrm !~ 'invoice_already_paid' then raise; end if; end;
  assert public.billing_event_record('evt_1', 'payment_link.paid', 'plink_TEST1'), 'event is new';
  assert not public.billing_event_record('evt_1', 'payment_link.paid', 'plink_TEST1'), 'event repeated';
  raise notice 'PAYMENT OK';

  -- the period ends: past_due with grace (still accepting), then cancelled (not accepting)
  update public.partners set paid_through = now() - interval '1 day' where id = part;
  select * into r from public.admin_billing_sweep(); assert r.o_past_due >= 1;
  select p.subscription_status, p.grace_ends_at into r from public.partners p where p.id = part;
  assert r.subscription_status = 'past_due' and r.grace_ends_at > now(), 'past due, in grace';
  assert public.clinic_accepting(part), 'accepts during grace';
  update public.partners set grace_ends_at = now() - interval '1 hour' where id = part;
  assert not public.clinic_accepting(part), 'stops after grace even before the sweep';
  perform public.admin_billing_sweep();
  select p.subscription_status into r from public.partners p where p.id = part; assert r.subscription_status = 'cancelled';
  select * into r from public.admin_billing_sweep(); assert r.o_past_due = 0, 'sweep repeats safely';
  raise notice 'LAPSE OK';

  -- paying again from cancelled returns to active (a trial never returns)
  select * into inv3 from public.admin_invoice_create(part, 3, doc);
  v_total := inv3.o_total_paise;
  perform public.billing_payment_apply(inv3.o_id, 'manual', 'upi-ref-123', v_total, 'INR');
  select p.subscription_status into r from public.partners p where p.id = part; assert r.subscription_status = 'active', 'back to active';
  assert public.clinic_accepting(part);

  -- refunds: partial records only; full takes the months back and the plan lapses; repeats change nothing
  select * into r from public.billing_refund_apply('manual', 'upi-ref-123', 'rf_1', 1000);
  assert r.o_new and not r.o_full, 'partial refund';
  select i.status into r from public.clinic_invoices i where i.id = inv3.o_id; assert r.status = 'partially_refunded';
  select * into r from public.billing_refund_apply('manual', 'upi-ref-123', 'rf_1', 1000); assert not r.o_new, 'refund repeated';
  select * into r from public.billing_refund_apply('manual', 'upi-ref-123', 'rf_2', v_total - 1000);
  assert r.o_new and r.o_full, 'full refund';
  select i.status into r from public.clinic_invoices i where i.id = inv3.o_id; assert r.status = 'refunded';
  select count(*) into n from public.billing_refund_apply('razorpay', 'pay_unknown', 'rf_3', 100); assert n = 0, 'unknown payment ignored';
  raise notice 'REFUND OK';

  -- a clinic member reads its own plan and invoices; a stranger gets nothing; no table is reachable directly
  perform set_config('request.jwt.claim.sub', doc::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_billing_plan(part); assert n = 1, 'member sees plan';
  select count(*) into n from public.clinic_billing_invoices(part); assert n >= 1, 'member sees invoices';
  select count(*) into n from public.clinic_billing_invoices(part) where pay_url is not null and status <> 'issued'; assert n = 0, 'no pay url on a settled invoice';
  reset role;
  perform set_config('request.jwt.claim.sub', stranger::text, true);
  set local role authenticated;
  select count(*) into n from public.clinic_billing_plan(part); assert n = 0, 'stranger sees no plan';
  select count(*) into n from public.clinic_billing_invoices(part); assert n = 0, 'stranger sees no invoices';
  begin perform 1 from public.clinic_invoices limit 1; raise exception 'table reachable'; exception when insufficient_privilege then null; end;
  begin perform public.admin_invoice_create(part, 1, stranger); raise exception 'admin fn reachable'; exception when insufficient_privilege then null; end;
  reset role;
  select count(*) into n from information_schema.routine_privileges
   where routine_name in ('admin_invoice_create', 'billing_payment_apply', 'billing_refund_apply', 'admin_billing_sweep', 'admin_billing_settings_set')
     and grantee in ('authenticated', 'anon', 'public');
  assert n = 0, 'owner and system functions are not reachable by signed-in users';
  select count(*) into n from pg_class c join pg_namespace s on s.oid = c.relnamespace
   where s.nspname = 'public' and c.relname in ('clinic_billing_settings', 'clinic_invoice_counters', 'clinic_invoices',
     'clinic_invoice_payments', 'clinic_invoice_refunds', 'clinic_billing_events') and c.relrowsecurity and c.relforcerowsecurity;
  assert n = 6, 'RLS enabled and forced on every billing table';
  raise notice 'ALL BILLING ASSERTIONS PASSED';
  raise exception 'rollback the test data' using errcode = 'P0001';
end $$;
