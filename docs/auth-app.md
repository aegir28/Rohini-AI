# Sign-up, sign-in and password reset in the Rohini AI app

The app has no website. Nobody is ever sent to a web address to confirm an account or reset a password. Instead the
person types a **6-digit code** from their email into the app.

## What the app does

| Step | App call | Where the code comes from |
|---|---|---|
| Create an account | `auth.signUp({ email, password })` (no return address) | Supabase emails the **Confirm signup** template |
| Confirm the account | `auth.verifyOtp({ email, token, type: "signup" })` | the 6 digits in that email; signs the person in |
| Send a new confirmation code | `auth.resend({ type: "signup", email })` | allowed again after **60 seconds** |
| Forgot password | `auth.resetPasswordForEmail(email)` (no return address) | Supabase emails the **Reset password** template |
| Check the reset code | `auth.verifyOtp({ email, token, type: "recovery" })` | the 6 digits in that email |
| Choose a new password | `auth.updateUser({ password })` | needs 12 or more characters, typed twice |
| Sign in | `auth.signInWithPassword` | email and password only |

**Continue with Google** is shown in the app. Google refuses to sign anyone in inside an embedded web view, so the app opens
Google's page in the phone's own browser. Google then sends the person to Supabase, and Supabase sends them back to the app
through the link `ai.rohini.app://auth/callback?code=...` (only this app opens that link; `AndroidManifest.xml`). The app
swaps the code for a session (PKCE). Code: `frontend/src/features/auth/google-auth.ts`, `MainActivity.deliverAuthLink`.

**You must do this once in Supabase** (Authentication, URL Configuration, Redirect URLs): add `ai.rohini.app://auth/callback`.
The Google provider must already be switched on there with your own Google OAuth client (the same one the website used; its
authorised redirect stays Supabase's own `https://<project>.supabase.co/auth/v1/callback`). Without the redirect entry, Supabase
sends the person to the site address instead and sign-in does not return to the app. Not tested against the real Supabase.

The auth code sends no `emailRedirectTo` and no `redirectTo`, and the app's Supabase client never reads a session out of
the address bar (`detectSessionInUrl` is off). A test (`frontend/src/__tests__/auth/email-codes.test.ts`) fails if a
return address appears again in the e-mail flows.

## Manual steps in Supabase (nothing here is done from the repository)

Project: `advisorai`. Open **Dashboard → Authentication**.

### 1. Email templates: use the code, not the link

Open **Emails → Templates**. For each of the two templates below, replace the whole body with the text shown. The
important part is `{{ .Token }}`; do **not** use `{{ .ConfirmationURL }}` (that is a link, and a link opens a website).

**Confirm signup**

Subject: `Your Rohini AI confirmation code`

```html
<h2>Welcome to Rohini AI</h2>
<p>Your confirmation code is:</p>
<p style="font-size:28px;letter-spacing:6px;font-weight:bold">{{ .Token }}</p>
<p>Type this code in the app to finish creating your account. It works for a short time only.</p>
<p>If you did not ask for this, you can ignore this email.</p>
```

**Reset password**

Subject: `Your Rohini AI password reset code`

```html
<h2>Reset your password</h2>
<p>Your reset code is:</p>
<p style="font-size:28px;letter-spacing:6px;font-weight:bold">{{ .Token }}</p>
<p>Type this code in the app, then choose a new password. It works for a short time only.</p>
<p>If you did not ask for this, you can ignore this email. Your password has not changed.</p>
```

### 2. Sign-in settings

**Sign In / Providers → Email**

- **Enable Email provider**: on.
- **Confirm email**: **on** (the app shows the code screen only when Supabase does not return a session at sign-up).
- **Minimum password length**: **12**. This matches the app, so the server enforces the rule even if someone bypasses the app.
- **Password requirements**: lower and upper case, digits and symbols are your choice. The app only asks for 12 or more
  characters and says "a passphrase works well". If you require more, change the hint in
  `frontend/src/features/auth/password-sign-up.tsx` to match.
- **Prevent use of leaked passwords**: turn it on if your plan offers it (it is a Dashboard-only toggle).
- **Email OTP length**: **6** (the app reads exactly 6 digits).
- **Email OTP expiration**: 600 to 3600 seconds. A shorter time is safer; 10 minutes (600) is a good start.

**Google**: keep the provider on (see above); add the app link to the redirect URLs.

### 3. Site URL and redirect URLs

The app never uses them. You may leave them, but they must not point at a website you do not control. If you have no
website, set **Site URL** to a placeholder you own and keep **Redirect URLs** empty.

### 4. Email sending limit (this will block real users)

Supabase's built-in email sender allows only a few emails per hour. Set up your own SMTP sender under
**Project Settings → Authentication → SMTP Settings** (any transactional provider), then raise **Rate limits** under
**Authentication → Rate Limits** to something sensible. Until then a sign-up or reset code may not arrive and the app will
show "Too many tries. Please wait a minute, then try again."

## Check it works (about ten minutes, on a phone or the emulator)

1. Create an account with a fictional address you can read. A 6-digit code arrives; type it; you land on the home screen.
2. Sign out. Sign in again with the password.
3. "Forgot password?": enter the address, type the code, choose a new 12+ character password, you land on the home screen.
4. Wrong code: the message is calm and the box clears. "Send a new code" is greyed out for 60 seconds and then works.
5. Look at the email: it shows only the code and no link.
