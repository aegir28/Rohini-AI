# What you must do in Play Console (Android release 1)

In this order. The code, the listing text and the answer sheets are ready; these steps need your Google account.

1. **Developer account**: complete identity verification and the one-time registration (personal accounts created recently
   must run a **closed test with at least 12 testers for 14 days** before production).
2. **Create the app**: name "Rohini AI", default language English (India), app (not game), free.
3. **Privacy policy**: publish the final text (`docs/legal/privacy-policy.md`, dated 23 Nov 2026) on a public page that needs no login and paste the URL. Do the same for the account-deletion page (`docs/legal/account-deletion.md`) and, if you like, the Terms (`docs/legal/terms-of-use.md`).
4. **App content** (left menu): Privacy policy; Ads = No; App access (give Play a test account with a few **synthetic**
   reports, since sign-in is required); Content rating (`play-content-rating.md`); Target audience = 18+; Data safety
   (`play-data-safety.md`); Health apps declaration (not a medical device, no diagnosis); Government apps = No; Financial
   features = None; Location and Purchase history declared in Data safety; News = No.
5. **Store listing**: paste `play-listing-v2.md` for English and Hindi (it replaces `play-store-listing.md`); icon, feature graphic, phone screenshots
   (screenshots are allowed in every build now).
6. **Play App Signing**: choose "Use Play App Signing" when you upload the first bundle.
7. **Upload**: Testing -> Closed testing -> Create release -> upload `app-release.aab` (use the next unused versionCode; for Testers Community use a build with Google Play Billing OFF).
   Add testers (an email list). Release notes from the listing file.
8. **Pre-launch report**: read what Google's automatic test finds; fix crashes.
9. **Production**: after the closed test and your own checks, promote the release. Choose a staged rollout (for example 10%).
10. **Before anyone real uses it**: decide the real-data question (see the final report): the app currently runs in
    synthetic-data mode and the provider is not zero-retention. The legal texts are final but not yet lawyer-reviewed: do that first.

Do not upload the `.apk`; it is only for installing on your own phone to test.
