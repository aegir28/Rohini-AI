# Demo account for a reviewer

> **DEMO ACCOUNT ONLY. SYNTHETIC DATA ONLY. NEVER use real patient information.**
> This account exists so one reviewer can try the product. Everything in it is made up. Do not type, paste or upload
> a real person's name, record, report, scan or identifier into it, ever.

The demo user is an ordinary user: the same sign-in, the same consent screen and the same row-level isolation as
anyone else. It has **no** administrator rights. This repository contains **no** password, **no** real email address
and **no** provisioning command for it, so creating it needs **no** service-role key.

## Why the account is created by hand

The repository has no safe admin or provisioning mechanism for Auth users: the backend never holds a key that can
create them (by design), and the only seed file, `supabase/seed.sql`, is for a throw-away local database (see
"Synthetic data" below). Rather than invent a bypass, the owner creates the user once in the Supabase Dashboard. It takes
about two minutes.

## 1. One-time Supabase settings (owner)

In the Supabase Dashboard for the project, **Authentication → Sign In / Providers** (names can differ slightly between
Dashboard versions):

1. **Email provider: enable it.** The app's email-and-password sign-in needs it. Keep **Google enabled** too: Google
   sign-in is unchanged.
2. **Confirm email: on.**
3. **Minimum password length: 12 or more** (Authentication → Policies / password settings).
4. The app has no sign-up form for email accounts, but Supabase's public sign-up endpoint is open while **Allow new
   users to sign up** is on. After the demo user (and your own Google account) exist, consider turning that setting
   **off** so nobody can register by calling the API directly. Existing users, Google or email, keep working. Turn it back
   on only when a new Google user must be added. This is the owner's decision; nothing in the code depends on it.

## 2. Create the demo user (owner)

1. **Authentication → Users → Add user → Create new user.**
2. **Email:** `advisorai.demo@<your-demo-domain>`, a mailbox on a domain you control. Never use a personal address.
3. **Password:** generate a long random one in your password manager (16+ characters). **Do not write it anywhere
   else**: not in Git, an issue, a pull request, chat, a screenshot, a ticket or an environment file. Share it with the
   reviewer through the same password manager, or any channel that is not a public or logged place.
4. **Tick "Auto Confirm User".** This confirms the email, so the reviewer can sign in at once. If the user appears as
   unconfirmed, delete it and create it again with that box ticked.

### What profile and role the user needs

Nothing else. Creating the Auth user fires the database trigger `on_auth_user_created`, which inserts the user's
`public.profiles` row. The user's role is Supabase's standard `authenticated`: a normal user. Do **not**:

* add the user's id to `ADVISORAI_ADMIN_USER_IDS` (that variable grants the admin metrics page),
* give the user any custom role or claim, or
* record their consent for them. At first sign-in the app shows its consent screen and the reviewer ticks it
  themselves.

## 3. Log in

1. Open the site's `/login` page.
2. Enter the demo email and the password in the **email** form (below "Continue with Google"). "Continue with Google"
   still works for everyone else.
3. Tick the consent box on the welcome screen, then you are in the chat home.

Wrong credentials, an unconfirmed account and too many attempts each show a short plain message. The page never says
which of the two fields was wrong. The password is never stored by the app, logged or put in a URL.

## 4. Synthetic data

* **What exists.** `supabase/seed.sql` seeds three fictional cases, but only for a **local or CI database**. It uses a
  fixed user id, sets no password and writes straight into tables as the database owner. **Do not run it against the
  cloud project.** There is no other supported seed or demo-data mechanism, and none was invented here, so **no
  synthetic data has been created for this account.**
* **The offline prototype** (no backend, `NEXT_PUBLIC_AUTH_MODE` unset) has three built-in fictional sample cases. That
  is a different mode from the demo account and needs no account.
* **For the demo account,** the person running the demo creates the case by hand, after signing in, with obviously
  made-up content. For example, in the chat box:

  > DEMO / SYNTHETIC / NOT REAL MEDICAL DATA. This is a made-up example. My made-up doctor recommended a made-up
  > procedure and I would like to understand it.

  Then enter any age, answer the safety check, and, if you attach a file, use one you made yourself whose name and
  first line say `DEMO / SYNTHETIC / NOT REAL MEDICAL DATA` (for example `DEMO-SYNTHETIC-NOT-REAL-report.pdf`).
* **What the reviewer sees.** While the AI provider is off (`ADVISORAI_AI_PROVIDER=fake`), reviews return scripted
  placeholder results, not real model output. Say so to the reviewer.

## 5. Reset the password

The app has no password-reset screen. To change the password, delete the demo user (section 6) and create it again
(section 2) with a new password. The account holds only synthetic cases, so nothing of value is lost.

## 6. Delete the demo account

1. Sign in as the demo user and **delete each case** (the case screen, "More about this case", "Delete this case").
   This also removes the case's uploaded files from private storage.
2. In the Dashboard: **Authentication → Users →** the demo user **→ ⋯ → Delete user.** The database removes the profile,
   cases, documents and every other row owned by the user (`on delete cascade`).
3. Check **Storage → documents** for a folder named with the user's id and delete it if anything remains (Auth
   deletion does not remove storage objects by itself).

## Checklist for the owner

- [ ] Email provider on, Google still on, confirm-email on, password minimum 12+.
- [ ] Demo user created with a real mailbox on your own domain and a password-manager password.
- [ ] Password shared through a password manager only.
- [ ] "Allow new users to sign up" decision made (section 1, point 4).
- [ ] The demo user is not in `ADVISORAI_ADMIN_USER_IDS`.
- [ ] Reviewer told: synthetic data only, results are placeholders while the provider is off.
- [ ] After the review: delete the account (section 6).
