# Sign-in in the Rohini AI app: Google only

Founder decision: the app (Android build and website) signs people in and signs them up with **Google only**. There is no
email-and-password box, no "forgot password", no e-mailed confirmation code and no password screen anywhere in the
frontend or the app build. Details of what the founder must set in Supabase and Google:
`company/engineering/google-only-signin.md`.

## What the app does

**Continue with Google** is the only button on the sign-in screen (`/login`). The sign-up screen (`/signup`) shows the
consent tick box and the same Google button, which stays greyed out until the box is ticked.

Google refuses to sign anyone in inside an embedded web view, so on Android the app opens Google's page in the phone's own
browser. Google then sends the person to Supabase, and Supabase sends them back to the app through the link
`ai.rohini.app://auth/callback?code=...` (only this app opens that link; `AndroidManifest.xml`). The app swaps the code for a
session (PKCE). Code: `frontend/src/features/auth/google-auth.ts`, `MainActivity.deliverAuthLink`. On the website the browser
is redirected to Google and back to the site, and the Supabase client reads the session from the address bar once
(`detectSessionInUrl` is on for the website and off in the app). None of this changed.

Kept as they were: sign-out (Settings, Security, "Switch account"), session handling (Supabase session in the browser
store, refreshed automatically), account deletion (`/profile/delete-account`), the consent screen, and the urgent-help and
safety features. The backend is unchanged: it only verifies the Supabase token.

**Mock sign-in.** With `NEXT_PUBLIC_AUTH_MODE` unset (local development and tests) the Google button opens a simulated
account chooser. That chooser is refused when `NEXT_PUBLIC_DEPLOY_CONTEXT=production`: the button is disabled and the mock
sign-in does nothing. A production build must set `NEXT_PUBLIC_AUTH_MODE=supabase`.

## You must do this once in Supabase and Google

See `company/engineering/google-only-signin.md` for the full list: Google provider switched on, redirect URL
`ai.rohini.app://auth/callback` added, Google OAuth client, and what to do with the Email provider.

## Check it works (about five minutes, on a phone or the emulator)

1. Open the app, tap **Continue with Google**, choose a Google test account in the phone's browser. You return to the app
   and see the consent screen, then the home screen.
2. Close the app completely and open it again: still signed in.
3. Settings, Security, "Switch account": you return to the sign-in screen, which shows only the Google button.
4. Check there is no email field, no password field and no "Forgot password" link on `/login` or `/signup`.
