# Demo account for a reviewer

> **DEMO ACCOUNT ONLY. SYNTHETIC DATA ONLY. NEVER use real patient information.**
> This account exists so one reviewer can try the product. Everything in it is made up. Do not type, paste or upload
> a real person's name, record, report, scan or identifier into it, ever.

The demo user is an ordinary user: the same Google sign-in, the same consent screen and the same row-level isolation as
anyone else. It has **no** administrator rights. This repository contains **no** password, **no** real email address
and **no** provisioning command for it, so creating it needs **no** service-role key.

## Why the account is created by hand

The repository has no safe admin or provisioning mechanism for Auth users: the backend never holds a key that can
create them (by design), and the only seed file, `supabase/seed.sql`, is for a throw-away local database (see
"Synthetic data" below). Rather than invent a bypass, the owner creates the user once in the Supabase Dashboard. It takes
about two minutes.

## 1. Sign-in is Google only

The app has no email-and-password sign-in (`docs/auth-app.md`). The demo and reviewer account is therefore a **Google
account**: make a plain Gmail address for it (never a personal one), keep its password in a password manager, and turn off
2-step verification on it for the review, or be ready to approve the prompt. In the Supabase Dashboard
(**Authentication, Sign In / Providers**) Google must be on. Whether to leave the Email provider on is the founder's choice;
see `company/engineering/google-only-signin.md`. "Allow new users to sign up" can be switched off after the demo account
has signed in once, so strangers cannot register through the API.

## 2. The demo user (owner)

There is nothing to create in the Dashboard: the demo user is created the first time the Google test account signs in (the
database trigger `on_auth_user_created` inserts the `public.profiles` row). Do **not**:

* add the user's id to `ADVISORAI_ADMIN_USER_IDS` (that variable grants the admin metrics page),
* give the user any custom role or claim, or
* record their consent for them. At first sign-in the app shows its consent screen and the reviewer ticks it themselves.

## 3. Log in

1. Open the site's `/login` page (or the app).
2. Tap **Continue with Google** and choose the Google test account.
3. Tick the consent box on the welcome screen, then you are in the chat home.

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

## 4b. The demo flow

Sign in → chat home → write what the (made-up) doctor said, optionally attach a synthetic file → age and sex → safety check
→ the case opens as a conversation → **Review my case** → progress while it runs → result cards in the conversation:

| In the conversation | What it is |
| --- | --- |
| What I found | the plain-language summary, each sentence with a **Source** chip |
| Specialist viewpoints | which specialists looked at the case, and what each found |
| The evidence behind this | how many statements are backed by the records and references |
| Putting it together | the AI reviewer's overall read: where viewpoints agree and differ |
| Questions worth asking | personalised questions for the real doctor |
| Your report | the full written report |
| Second opinion | add another doctor's note and compare the two |

Each card links to its full page. If a report cannot be read, the conversation says which one and what would help. If a
part cannot load, only that card shows a retry; the rest stays. If the review finishes with gaps, a note says so. Typing
"questions", "evidence", "report", "specialists" or "second opinion" brings the matching card back.

## 4c. Running the demo without any paid AI service

No model provider is called anywhere in the demo, and **no provider key exists**. Real AI is switched off; the repository's
fake provider is the default (`ADVISORAI_AI_PROVIDER=fake`). The text sent to a model is only ever de-identified synthetic
text, and the privacy gate refuses a real provider that is not verified.

* **Quickest, no backend at all (offline prototype).** `cd frontend && npm install && npm run dev`, open
  <http://localhost:3000>, choose "Continue with Google" (a simulated chooser, no Google account is used). In a case with no
  reports, open **No reports handy? Try a sample case** and pick one of the three fictional samples; one is built to show an
  unreadable report and a review with gaps. The sample controls also let you choose how the review ends (all well, with
  gaps, or failed). This mode has no real sign-in, because it has no accounts.
* **Full stack.** Start the backend, database and sign-in as in `frontend/README.md` and `backend/README.md`
  (`NEXT_PUBLIC_API_MODE=http`, `NEXT_PUBLIC_AUTH_MODE=supabase`), with the backend on its default fake provider. Reviews
  then run through the real pipeline with scripted answers: the structure, evidence handling, safety checks and results are
  real, the clinical content is placeholder. The orchestration service is set up as in `docs/n8n.md`.

**Real patient data must never be used, in any mode.** Not in the chat, not in an attached file, not in a name.

## 5. Delete the demo account

1. Sign in as the demo user and **delete each case** (the case screen, "More about this case", "Delete this case").
   This also removes the case's uploaded files from private storage.
2. In the Dashboard: **Authentication → Users →** the demo user **→ ⋯ → Delete user.** The database removes the profile,
   cases, documents and every other row owned by the user (`on delete cascade`).
3. Check **Storage → documents** for a folder named with the user's id and delete it if anything remains (Auth
   deletion does not remove storage objects by itself).

## Checklist for the owner

- [ ] Google provider on in Supabase (redirect URLs as in `company/engineering/google-only-signin.md`).
- [ ] A Google test account (own Gmail address for this, password in a password manager) has signed in once.
- [ ] Credentials shared through a password manager only.
- [ ] "Allow new users to sign up" decision made.
- [ ] The demo user is not in `ADVISORAI_ADMIN_USER_IDS`.
- [ ] Reviewer told: synthetic data only, results are placeholders while the provider is off.
- [ ] After the review: delete the account (section 5).
