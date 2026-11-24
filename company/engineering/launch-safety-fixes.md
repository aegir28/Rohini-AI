# Launch safety fixes (branch `claude/launch-safety-fixes`)

Source: the launch-readiness QA audit of 2026-11-24 (`company/launch/qa-report.md` on branch `claude/relaxed-gauss-mb0xu4`;
that file is not in this branch). Scope: the code and doc defects P0-1, P0-3 (docs), P0-6, P1-6, P1-7, P1-9.
Nothing is merged, deployed or run against a live database. Every new switch defaults to today's behaviour.

## What changed

| QA item | Change | Where |
|---|---|---|
| P0-1 notice | First-run screen "This is a test version. Please use sample, fictional records only..." shown after sign-in and before the consent screen, until the person taps "I understand". It shows again after a sign-out (the flag is cleared with the other on-device data). English, Hindi, Hinglish | `frontend/src/components/app/test-version-notice.tsx`, `frontend/src/i18n/test-version-text.ts`, `frontend/src/components/layout/app-shell.tsx` |
| P0-1 banner | Persistent line "Test version: use sample, fictional records only." on every upload box (case upload, new case, second opinion), above the chat composer on Home and inside a case, and on the consent screen. Not dismissible | same component; `components/case/documents.tsx`, `components/chat/chat-home.tsx`, `components/chat/case-conversation.tsx`, `components/profile/onboarding.tsx` |
| P0-1 consent | One sentence added to the consent text: "This is a test version: I will add only sample, fictional records." (en, hi, hinglish) | `frontend/src/i18n/profile-text.ts` |
| P0-1 invite-only | `ADVISORAI_INVITE_ONLY` (default false). When true only user ids in `ADVISORAI_INVITE_USER_IDS` or emails in `ADVISORAI_INVITE_EMAILS` (comma separated, compared in lower case) may create a case, ask for an upload URL, complete an upload, or start or restart an analysis. Others get 403 `NOT_INVITED`. Reading is never blocked | `backend/app/api/launch_gate.py`, `backend/app/core/config.py`, `render.yaml` |
| P0-1 kill switch | `ADVISORAI_NEW_CASES_ENABLED` (default true). When false the same five write routes answer 423 `NEW_CASES_PAUSED` with "New cases and uploads are temporarily paused. Your saved records are still available." Existing cases, documents and reports stay readable. The kill switch wins over the invite list | same |
| P1-6 | `apiErrorText()` maps every backend `ErrorCode` (and HTTP 429) to a catalogue key; used in the 8 places that showed `ApiError.message` (Home composer, case conversation x2, new case x2, upload page x2, second opinion, re-analysis). Hindi readers never see the server's English sentence; an unknown code gets the screen's own fallback in the chosen language. English readers keep a short specific server sentence except for technical codes. A test fails if a backend `ErrorCode` has no key | `frontend/src/lib/api/error-text.ts`, `en.ts` and `hi.ts` keys `apierr.*` |
| P1-7 | `clearHealthDataOnDevice()` removes `sevoai.*`, `advisorai.*` and `rohini.*` keys from localStorage and sessionStorage (drafts, last person, seen cases, mock data, pending consent, first-run flag), keeping colour theme, text size and chosen language. Called on sign-out (real and mock), on the Supabase `SIGNED_OUT` event and before sign-out in account deletion | `frontend/src/lib/app/clear-local-data.ts`, `auth-context.tsx`, `profile/delete-account/page.tsx` |
| P1-9 | The landing line no longer gives a count: "AI specialist perspectives, chosen for your case, read your records. A separate AI step brings them together. No doctor has reviewed your report." (en, hi). Key renamed `land.51` to `land.perspectives`. A guard test blocks a literal "51" count, "AI doctor" and "Interim Doctor" in the landing text, public pages and the Play listing. The in-app "N of M specialist reviews completed" is computed from the run, so it was left | `frontend/src/__tests__/ui/public-claims.test.ts` |
| P0-6 | Play listing "What's new" rewritten for 1.0.8 (versionCode 15), from verified changes only; the 1.0.2 "Save as PDF" promise is gone | `docs/launch/play-store-listing.md` |
| P0-3 (docs) | `play-data-safety.md` and `play-content-rating.md` rewritten to match the manifest (INTERNET, BILLING, POST_NOTIFICATIONS, coarse and fine location) and the code (location sent to `GET /partners/nearby`, FCM token, Play Billing). Every answer the founder must confirm is marked `[FOUNDER CONFIRM IN PLAY CONSOLE]` or `[OWNER + counsel]`. `docs/security-app.md` and `docs/app-test-checklist.md` section 7 list the same five permissions; `docs/security.md` no longer claims a "Demo / Prototype" UI notice that did not exist | `docs/launch/`, `docs/` |

## Flags and what the founder must configure

| Setting | Default | To turn on | Notes |
|---|---|---|---|
| `ADVISORAI_INVITE_ONLY` | `false` | set `true` in the Render dashboard | With an empty list nobody can create cases. Fill the list first |
| `ADVISORAI_INVITE_USER_IDS` | empty | Supabase user ids, comma separated | Strongest: ids cannot be spoofed |
| `ADVISORAI_INVITE_EMAILS` | empty | emails, comma separated | Works only if Supabase email confirmation is ON, otherwise someone could sign up with an invited address. Google sign-in emails are verified by Google |
| `ADVISORAI_NEW_CASES_ENABLED` | `true` | set `false` to pause | The kill switch |

**No-deploy flip:** the repo has no database-backed runtime config (no settings table or admin toggle), so the switches are
environment variables. Changing an environment variable in the Render dashboard restarts the service with the new value; it is not a
code deploy and needs no merge. The restart time was not measured. A true instant toggle would need a new table and an admin route (not built;
see "What remains").

`render.yaml` now lists the four variables with their default values so the dashboard shows them (the two list variables are
`sync: false`, so Render asks for their values). The blueprint is applied only when the founder syncs it.

## Tests run (this branch)

* Backend: `tests/unit/test_launch_gate.py` (24 tests: defaults unchanged, all five gated routes paused and invite-only, reads stay open, 401 still wins, list parsing, env vars, kill switch beats invite). With `tests/contract`, `test_auth_and_me.py`, config and error tests: 550 passed. Ruff clean; mypy clean on the new file.
* Frontend: new `error-text.test.ts`, `clear-local-data.test.ts`, `test-version-banner.test.tsx`, `public-claims.test.ts`, three added cases in `onboarding-shell.test.tsx`. Full run: 121 files, 1172 tests, all pass. `tsc --noEmit` and `eslint .` clean.
* `python scripts/repo_guards.py`: ok.
* Not run: the full backend unit suite (about 187 files; the QA audit could not finish it in 15 minutes either), integration tests, Android build, anything on a phone.

## Risks and caveats

* **Invite-only needs the email claim.** The verified token's `email` claim is now read (`VerifiedClaims.email`, `CurrentUser.email`, default `None`). It is used only for the allowlist and is never logged or stored. If a token has no email, only the user-id list can admit that person.
* **The gate covers new work, not every write.** Gated: create case, upload URL, complete upload, start analysis, start re-analysis. Not gated: chat questions on an existing case, adding people, clinic sends, credits and payments. Say if any of those should pause too.
* **Paused answers use HTTP 423, not 503.** The app's patient client retries 502, 503 and 504 for up to 90 seconds on safe calls; 423 is not retried, so the person sees the message at once.
* **The consent sentence changed without a version bump.** `CONSENT_VERSION` was left alone. Counsel should confirm the wording; if it counts as a new consent, bump the version.
* **First-run notice is per device and cleared at sign-out**, so a shared phone shows it again for the next person. A person who clears app data sees it again. It is a notice and a control on people, not a technical block: nothing inspects an upload.
* **Clearing on sign-out removes unsent drafts** (a person who signs out loses what they typed). That is the point of P1-7.
* The Hindi texts (`apierr.*`, test-version, consent sentence, Play "What's new") were written by the engineering bot and are **not reviewed by a native speaker** (QA P1-12 stays open).
* The Play "What's new" lines are checked against code and commits, not against a phone. The founder confirms each line on the build.

## What remains from the QA list (not done here)

* P0-1 residual: nothing stops a real record being uploaded once a person is let in. Decide the invite list and switch `INVITE_ONLY` on before any outside tester; real data still needs the release gates.
* P0-2 (privacy policy and deletion URLs, counsel), P0-4 (prove account deletion), P0-5 (phone run): not in this task.
* P0-3 code side: the founder decides per feature (location, push, billing) whether to keep the permission in the Play build (`docs/launch/play-data-safety.md` section 2). If a permission is removed, the manifest, the docs and the build flags must change together.
* P0-6 residual: `docs/launch/play-console-checklist.md` still says versionCode 3 / 1.0.2, `docs/app-release-checklist.md` still says "Play Billing: not implemented" and "Financial features: none", and `README.md` says there is no AI. Whether print/PDF exists (`MainActivity.java`, `print/page.tsx` still implement it while 1.0.6 notes say removed) is undecided.
* P1-1, 1-2, 1-3, 1-4, 1-5, 1-8, 1-10 to 1-13 and all P2 items: untouched. P1-8 (consent can fail silently and is not enforced by the server) is related and small; suggested next.
* A database-backed kill switch with an admin toggle (instant, no restart), if the restart delay is not acceptable.
* The error-code map covers the eight screens in the audit. Other places that may print a server message (clinic, appointments, auth forms) were not searched or changed; the evidence review already maps to its own keys.
