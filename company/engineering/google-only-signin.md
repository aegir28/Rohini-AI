# Google-only sign-in (founder decision)

Branch `claude/google-only-signin` (not merged, not deployed, no migration, no live database touched, synthetic data only).
Status: built and tested offline. Never run against the real Supabase and Google settings; it needs the founder steps below.

## 1. What changed

Removed from the frontend and the Android build (the app is the same Next.js export):

* the email-and-password sign-in form, the sign-up form, "Forgot password?", the reset-password page (`/reset-password`),
  the 6-digit email-code confirmation screens, the "Sign in | Create account" tabs, and the "Change or reset password" row
  in Settings, Security;
* the code behind them: `password-auth.ts`, `password-sign-in.tsx`, `password-sign-up.tsx`, `password-recovery.tsx`,
  `email-code-form.tsx`, `auth-tabs.tsx`, `lib/auth/credentials.ts`, and the matching functions on the auth context;
* all their text in English, Hindi and Hinglish (`i18n/en.ts`, `hi.ts`, `app-text.ts`).

Kept exactly as they were: Continue with Google (website redirect; Android hand-off to the phone's browser and return
through `ai.rohini.app://auth/callback`, `google-auth.ts`, `MainActivity.deliverAuthLink`, PKCE), sign-out, session
handling, account deletion, the consent tick box and consent screen, the urgent-help and safety features, and the
whole backend (it only verifies the Supabase token; JWT checks untouched).

Screens now: `/login` shows the Google button, a line for clinics, and the Terms and Privacy links. `/signup` shows the
consent tick box and the Google button (greyed until ticked). Screens in all three languages show no email field, no
password field and no email links.

Mock sign-in (simulated account chooser) stays for local development and tests only. It is now refused when
`NEXT_PUBLIC_DEPLOY_CONTEXT=production` (button disabled, `signIn` does nothing), so a production build cannot reach it.
A production build must have `NEXT_PUBLIC_AUTH_MODE=supabase`.

Tests: new `__tests__/auth/google-only-screens.test.tsx` (login and sign-up show only the Google button, no input, no
password or email wording, in English, Hindi and Hinglish); `hygiene.test.ts` now fails if any source calls
`signInWithPassword`, `signUp`, `resetPasswordForEmail`, `verifyOtp`, `resend` or `updateUser`, or if the removed files come
back; tests of the removed UI deleted.

## 2. What the founder must do in Supabase and Google (red: only the founder)

Supabase project `advisorai`, Dashboard, Authentication.

1. **Sign In / Providers, Google: on.** Paste the Web OAuth client ID and secret (kept only in Supabase, never in the repo).
2. **Email provider.** Two choices, both safe for the app:
   * *Recommended:* leave **Allow new users to sign up** on (Google needs it for first sign-ins) but **disable the Email
     provider**. This closes the password API door so nobody can register or sign in with a password by calling the API
     directly. It also stops email-and-password sign-in for existing users (see section 3).
   * Or leave the Email provider on. The app will not show it, but the API still accepts it. Not recommended; ADR 0009 already
     says the production project should have email sign-ups disabled.
   Also keep **Allow anonymous sign-ins: off**.
3. **URL Configuration, Redirect URLs:** add `ai.rohini.app://auth/callback` (Android return link). Also keep the website
   address(es) you use. **Site URL** should be the real website address, or a placeholder you own.
4. **Google Cloud Console** (APIs and Services, Credentials):
   * One **Web application** OAuth client. This is the one whose ID and secret go into Supabase. Its *Authorized redirect URI* is
     exactly Supabase's callback: `https://<project-ref>.supabase.co/auth/v1/callback`. Authorized JavaScript origins: the
     website address.
   * The app does not use the native Google sign-in SDK; it sends the person to Google through the phone's browser and Supabase.
     So **no Android OAuth client is needed for sign-in to work as built**. If you later add a native Google button (Credential
     Manager), you will need an **Android OAuth client** with package name `ai.rohini.app` and the SHA-1 fingerprints below.
   * Fingerprints, to register then and to keep on hand: (a) the **upload key** SHA-1/SHA-256, from
     `keytool -list -v -keystore <path>\rohini-upload.jks -alias rohini-upload`; (b) the **Play App Signing key** SHA-1/SHA-256,
     which is a different certificate: Play Console, the app, **Test and release, App integrity, App signing** (or Setup, App
     signing), "App signing key certificate". Apps installed from Play are signed with (b), so (b) is the one that must be
     registered, plus (a) for builds you sideload. Not verified here; I have no access to either console.
   * OAuth consent screen: publishing status **In production** (a "Testing" app only lets listed test users in and shows a
     warning), app name, support email, privacy policy link, and the `email`, `profile`, `openid` scopes only. If Google asks for
     verification, only basic scopes are used, so it is normally quick.
5. Test on a real phone with `docs/app-test-checklist.md` section 1.

## 3. Consequence for existing email-and-password users

* They can no longer sign in with their password: the form is gone, and if you disable the Email provider the API refuses it too.
* If their Google account uses the **same email address** and that address was confirmed, Supabase (with automatic linking of
  identities by verified email, its default) signs them in to the **same** account, so their cases and credits are still there. I
  have not tested this against the live project; confirm in a test.
* If their Google email is **different** (or the old email was never confirmed), Google sign-in creates a **new, empty account**.
  Their old cases stay in the database under the old user id but they cannot reach them from the app. There is no merge tool.
* How many accounts could be affected: **not known; I did not query the live database.** The product is in a synthetic-data,
  closed-test stage, so the number is probably small, but that is an estimate, not a measurement. Recommended check (read-only,
  run by the founder in the Supabase SQL editor):

  ```sql
  select
    count(*) filter (where not exists (select 1 from auth.identities i
                                       where i.user_id = u.id and i.provider = 'google')) as email_only_accounts,
    count(*) filter (where exists (select 1 from auth.identities i
                                   where i.user_id = u.id and i.provider = 'google')) as google_accounts,
    count(*) as all_accounts
  from auth.users u;
  ```

  Then for each email-only account see whether it owns cases (`public.cases` by `user_id`) and whether the email is a Gmail
  address (those link automatically). Decide per account: tell the person to use the matching Google account, or move the cases
  by hand. Any message to users is red (founder sends).
* Demo and reviewer accounts made with a password (`docs/demo-accounts.md`) stop working in the app; use Google test accounts.

## 4. Play Console, App access note

Google Play reviewers must be able to get past sign-in. With Google-only sign-in they need a **Google account**, not an
email-and-password pair.

1. Make a dedicated Gmail address for review (not a personal one). Set a long password kept in a password manager. Turn off
   2-step verification for it during review (reviewers cannot receive a code), and do not attach a phone number or recovery
   data you need. Sign in to the app with it once yourself, tick consent, and make one obviously fictional case so the home
   screen is not empty. If this is a new Google account, Google may ask for a verification step on first use from a new
   device; do that sign-in from a normal phone first.
2. Play Console, **Monitor and improve, App content, App access**: choose "All or some functionality is restricted" and add
   instructions. Suggested text (edit before use):

   > Rohini AI signs in with Google only; there is no email-and-password login. Test account (Google): `<review gmail address>`,
   > password `<password>`. Steps: open the app, tap "Continue with Google", choose "Use another account" if asked, enter the
   > address and password above, approve if asked, tick the consent box, tap Continue. The account holds only fictional data.
   > No second step is needed. Rohini AI helps people understand their records and prepare for a doctor's visit; it does not
   > diagnose or advise treatment.

3. Put the credentials only in the Play Console form (it is private). Never in Git, chat or email. Change the password after
   the review.
4. Risk: if Google flags the review account as suspicious it may ask for a phone check and the reviewer gets stuck, which is a
   common cause of rejection. Test the exact steps on a clean phone the day before submitting.
5. The data-safety form still says email is collected (Google supplies the address); no change needed, but check that the
   form does not mention passwords.

## 5. Risks

* Every user now depends on Google and on the Supabase Google settings being right; a mistake locks everyone out. Test before
  any release.
* The Android build was never run against the real Supabase and Google settings (`docs/auth-app.md`); this change does not make
  that test unnecessary.
* People without a Google account cannot use the app. That is the founder's decision; noted for the record.
* Tests use mocks; no real Google round trip was possible in the build environment.
