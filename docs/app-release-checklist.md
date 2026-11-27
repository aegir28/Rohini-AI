# Putting Rohini AI on Google Play: what you must do

Simple words. Items marked **[you]** only you can do. App id: **ai.rohini.app**.

## A. Before you open Play Console
1. **[you]** Create your upload key and back it up in two places: `mobile/RELEASE.md`.
2. **[you]** Apply the account-deletion migration and test it on a throwaway account: `docs/account-deletion-plan.md`.
3. **[you]** On Render set `ADVISORAI_CORS_ORIGINS=https://localhost` (see `docs/deployment.md`). Without it the app cannot talk to the backend.
4. **[you]** Decide the credits policy for testers (see the end of `docs/play-billing-plan.md`).
5. **[you]** Finish and publish the privacy policy and the account-deletion page on a free page host: `docs/legal/privacy-policy.md`,
   `docs/legal/account-deletion.md`. Resolve every [LAWYER REVIEW] and [TO CONFIRM] mark first. Keep the two web addresses.
6. **[you]** Build the signed bundle (`npm run bundle:release`) and run the phone checklist: `docs/app-test-checklist.md`.

## B. In Play Console (Create app)
- **App details:** name Rohini AI, default language, app (not game), free.
- **Store listing:** short description (80 characters), full description, icon 512x512, feature graphic 1024x500, at least 2 phone
  screenshots. The release app blocks screenshots, so take them from a debug build or an emulator. Do not promise diagnosis, treatment
  or medical advice; say it helps you understand your records and prepare for a doctor.
- **Privacy policy URL:** the address from step A5.
- **App access:** the app signs in with Google only, so reviewers need a **Google test account** (a plain Gmail address made for this, with a password and no 2-step verification, or one you can approve). Choose "All or some functionality is restricted", and paste the instructions in `company/engineering/google-only-signin.md`. Fictional data only.
- **Ads:** none. **Content rating:** answer the questionnaire honestly (health information, no user-to-user chat).
- **Target audience:** adults. Say it is not designed for children. [LAWYER REVIEW]
- **Data safety form:** collected: email, the name you give, health information, photos, files, and app diagnostics if any [TO CONFIRM];
  shared with service providers for processing (database, hosting, AI model provider); encrypted in transit; **users can request
  deletion** (give the account-deletion page address). Do not tick "no data collected".
- **Health apps declaration:** declare that the app provides health information and does not diagnose or treat. Do not submit a
  "not a medical device" statement until counsel confirms. [LAWYER REVIEW: whether any medical-device or health-regulator status applies]
- **Account deletion:** give the in-app path (Settings → Delete my account) and the web address from step A5.
- **Financial features / payments:** none in this version (the app takes no money).
- **Other declarations (government, news, etc.):** answer "no" unless true.
- **Target API level:** the bundle targets Android 16 (API 36). Check Play Console's notice for the current requirement.

## C. Release
1. Testing → **Closed testing** → create a track → add testers (an email list). Personal developer accounts created after November 2023
   normally must run a closed test with **at least 12 testers for 14 days** before production access [TO CONFIRM the current Google rule].
2. Create release → upload `app-release.aab` → choose **Play App Signing** → release notes → roll out to testers.
3. Fix what testers report, raise `appVersionCode` in `mobile/android/variables.gradle`, build again, upload again.
4. Apply for production only after the test period and the items above are done.

## D. What is NOT proven (plan around this honestly)
- **Clinical validation:** no clinician has validated the reports. Output is AI-generated and can be wrong.
- **Legal review:** privacy policy, terms, consent wording, DPDP Act duties, and data-processing agreements with Supabase, Render, n8n and
  the AI provider: none reviewed by counsel.
- **Real-data gates:** `registry/release_gates.yaml` still holds BLOCKED gates; the project's own rule is synthetic data only. The app must
  not claim to be ready for real patient records until the gates are closed. [LAWYER REVIEW: what the store listing may say]
- **Play Billing:** not implemented (`docs/play-billing-plan.md`). The app cannot sell credits.
- **Google sign-in:** built (browser hand-off and return link) but never run against your real Supabase and Google settings. Add `ai.rohini.app://auth/callback` to the Supabase redirect URLs first (`docs/auth-app.md`) and test it on a real phone.
- **Custom SMTP in Supabase:** no longer needed for sign-in (Google only, no e-mailed codes). Only needed if you later send other e-mail.
- **Keystore-backed session storage:** not done (`docs/security-app.md`).
- **On-phone behaviour:** the release build, secure screens, camera, keyboard, Back button and font scaling were never run on a real phone.
- **Account deletion SQL:** written, not applied, not run against a database.
