# "Your summary is ready" notifications (Android)

When a review ends with a summary, the person's phone gets one notice: **Rohini AI: Your summary is ready.** (English, Hindi or
Hinglish, the phone's language setting when it registered). Tapping it opens that case.

## What goes in the notice, and what never does
Only the title "Rohini AI", one fixed sentence (`BODY` in `backend/app/push/service.py`), and the case id in the data part so a tap
can open it. No name, case title, finding or any health detail; the lock screen shows it as private. A test keeps the sentences
free of numbers and medical words.

## How it works
```
Settings switch / first review ──► page (frontend/src/features/push) ──► window.RohiniPush (PushNotifications.java)
        asks Android once (13+), gets the Firebase token ◄────────────────┘
page ──POST /me/push-devices {token, locale}──► public.push_device_register()   (RLS, auth.uid(); one phone, one account)

review ends (LocalRunner._end) ─► hook ─► PushService.notify_summary_ready ─► push_devices_for_owner (system role)
        ─► FCM HTTP v1 (service account) ─► phone ─► tap ─► MainActivity.deliverPushOpen ─► page opens /cases/<id>
```
* **Opt-in per account, per phone.** The choice is saved per signed-in account (`features/settings/notify.ts`). A person is asked
  once, when they start their first review, and can change it in Settings (the row appears only in the Android app).
* **Sign-out** unregisters this phone first, so it stops getting the signed-out person's notices. A token that moves to another
  account moves with it in the database, so one phone never gets two people's notices.
* **Dead tokens** (FCM `UNREGISTERED`) are deleted when a send finds them. At most 10 phones per account.
* **Account deletion** removes the phones (`on delete cascade`).
* **Never blocks a run.** The hook runs after the run is finished and saved; any failure is logged by type only.

## What you must set up (nothing here can be done from the repo)
1. **Firebase project** with an Android app `ai.rohini.app`. Download **`google-services.json`** into `mobile/android/app/`
   (git-ignored; the Gradle file applies the plugin only when it exists). Without it the app builds and runs, the Settings switch
   says notifications are not available in this version, and nothing is collected.
2. **Service account** with the "Firebase Cloud Messaging API (V1)" role. Put its JSON key in the backend environment:
   `ADVISORAI_FCM_SERVICE_ACCOUNT_JSON` and `ADVISORAI_PUSH_ENABLED=true`. Off by default; when off, phones can register but
   nothing is sent.
3. **Run the migration** `supabase/migrations/20261110000001_push_devices.sql` (rollback in `supabase/rollback/`).
4. **Play Console:** update the Data safety form (see the OWNER note in `docs/launch/play-data-safety.md`) and the privacy policy.
5. Raise `versionCode` in `mobile/android/variables.gradle` for the release.

## Known limits
* Both paths send notices: the local runner's finished hook, and (for runs finished by n8n) the service's run-ended hook wired in `main.py`.
* The Android code (`PushNotifications.java`, the `MainActivity` changes) was written without an Android SDK and has **not been
  compiled or run on a device**. Build it (`npm run apk:debug`) and try the flow below before releasing.
* A notice shown while the app is open is not displayed (the screen already shows the result).

## Try it on a device
1. Debug APK with `google-services.json`; backend with the two settings above and the migration applied.
2. Sign in, start a review: Android asks to allow notifications. Allow.
3. Close the app. When the review ends the notice arrives; tapping it opens that case.
4. Settings: switch off, confirm no notice arrives for the next review. Sign out, confirm the same.
