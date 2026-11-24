# Onboarding a clinic (the owner's steps)

## The easy way: the Owner console in the app

1. Set your own user id as an owner on Render (once): service `sevoai-backend` → Environment →
   `ADVISORAI_ADMIN_USER_IDS` = your Supabase user id (a UUID; it is not a secret). Several ids are comma-separated.
   Save and let it redeploy.
2. Open the app signed in as that account. The menu shows **Owner console**. Open it → **Clinics and doctors**.
3. **Applications waiting**: call the number, check the registration number (state medical council, or the hospital's
   registration). Then:
   - type the **code** for the sign (or leave it empty and one is made from the name),
   - paste the **place** (Google Maps: long-press the clinic, copy the two numbers, for example `22.7196, 75.8577`),
   - tick **I called this number and a person answered**,
   - **Approve** (the clinic opens on its one-time 30-day trial and its applicant becomes its member), or **Reject**.
   A clinic with no place on the map, or whose phone you have not confirmed, is not shown in Nearby.
4. **Clinics and doctors** lists everyone with their plan, reports and verification. From each row you can confirm the
   phone, save a location, and clear reports after checking a hidden listing.

Paid plans: clinic billing is built but OFF (see `company/engineering/clinic-billing.md`). Until the founder switches it on, record a paid clinic with a manual invoice (owner API in that note) or with the SQL below.

## The same thing in SQL (a fallback)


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

## 5. The clinic sets its own hours (no action from you)

After approval the clinic opens **Clinic** in the app. The card **Your hours** shows 7 days by morning, afternoon and
evening. Tap a box to open or close that part of the day, type how many requests it will take for one part of a day
(1 to 200, default 10) and tap **Save hours**. **Open every day** removes the schedule again. Until a clinic saves hours it
is open every day with no limit. Patients then see only the open days and parts; a part that is full or closed is refused.
The top of the Clinic screen is **Today**: confirmed appointments by part of the day, with **Came** and **Did not come**.
The evening before (17:00 to 20:00 India time) each patient with a confirmed appointment gets one notice, "You have an
appointment tomorrow." Setting `ADVISORAI_APPOINTMENT_REMINDERS_ENABLED=false` on Render turns the reminders off.

Appointments and cases reach the clinic inside the app (Clinic → Appointment requests / inbox). Phone notices carry no
names and no health details.
