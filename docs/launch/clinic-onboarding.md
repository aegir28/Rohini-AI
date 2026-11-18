# Onboarding a clinic (administrator steps)

A clinic, hospital, lab or doctor applies inside the app (Settings → Register your clinic or doctor). Nothing is listed
until a person checks it. Run these in the Supabase SQL editor (project "Rohini AI"). Never skip the phone call:
patients are sent to what is listed.

## 1. See who applied

```sql
select * from public.admin_partner_application_list();
```

## 2. Call the number, check the registration number

Check the doctor's registration with the state medical council (or the hospital's registration). If it does not check
out, reject it (step 3b).

## 3a. Approve (creates the clinic on its one-time 30-day trial and makes the applicant its member)

```sql
select public.admin_partner_application_decide('<application id>', true, null);   -- null = a code is made for you
-- or choose the code printed on the sign (4 to 24 letters or digits):
select public.admin_partner_application_decide('<application id>', true, 'AAROGYA');
```

It returns the new clinic's id. Then place it on the map and mark the phone verified, or it will not appear in "near you":

```sql
select public.admin_partner_set_location('<clinic id>', 22.7196, 75.8577);      -- latitude, longitude (Google Maps: right-click the place)
select public.admin_partner_set_phone_verified('<clinic id>', true);            -- only after the call in step 2
```

## 3b. Reject

```sql
select public.admin_partner_application_decide('<application id>', false, null);
```

## 4. Later

```sql
select * from public.admin_partner_list();                                       -- trial, plan, hidden, reports
select public.admin_partner_set_subscription('<clinic id>', 'clinic', 1999, 'active');   -- when they start paying (a trial cannot be given twice)
select public.admin_partner_member_add('<clinic id>', 'second.doctor@example.com');       -- another login for the same clinic
select public.admin_partner_clear_reports('<clinic id>');                                 -- after checking a hidden listing
```

Appointments and cases reach the clinic inside the app (Clinic → Appointment requests / inbox). Phone notices carry no
names and no health details.
