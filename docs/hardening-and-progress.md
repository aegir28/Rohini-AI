# Hardening, alerts and progress tracking (what was added, and how to run it)

All of this is code that runs without a model. Nothing here changes what a specialist or the report says about a person.

## Accuracy
* **Hedged findings stay hedged.** "possibly atypical", "suspicious nodule", "cannot be excluded", "may represent" are now treated as
  suspicions, not facts (`docintel/normalize.py: is_hedged`). A negated hedge ("no suspicious lesion") is not a suspicion. Evaluation:
  `uncertainty_preservation` 0.78 to 1.00.
* **A dose is a number.** A lone digit with a unit ("5 mg", "2 tablets", "7 days", "9%", "three days") is now checked against the
  evidence like any other number. A label ("type 2", "stage 3") is still not (`orchestration/verification.py`).

## Speed and readability
* **Plain-language fallback** (`safety/plainer.py`). If the model rewrite of a hard report sentence fails or is refused, a fixed pass
  splits long sentences at safe clause boundaries and swaps formal words for everyday ones. It never changes a number, a negation, a
  medical term or a date, and the same faithfulness check as the model rewrite still applies.

## Protection and operations
* **Rate limits** (`core/ratelimit.py`): 240 calls a minute per person on any route, plus daily caps (40 analyses, 300 uploads,
  400 chat messages). In memory, per backend instance.
* **Admin roles** (`auth/roles.py`): `viewer` reads dashboards, `reviewer` also rates and approves, `owner` also re-analyses and
  grants credits. `ADVISORAI_ADMIN_USER_IDS` are owners, so nothing changes for a deployment that already has them. Add others with
  `ADVISORAI_ADMIN_ROLES=uuid:viewer,uuid:reviewer`.
* **Unfinished uploads are cleaned up** (`services/upload_sweeper.py`, migration `20261111000001_stale_upload_sweep.sql`). Every 15
  minutes, `pending_upload` documents older than `ADVISORAI_STALE_UPLOAD_MINUTES` (default 120, never under 15) are deleted with their
  half-sent files. Finished documents are never touched. The migration was applied and checked on PostgreSQL 16; apply it to the cloud
  project with the manual `supabase-cloud-deploy` workflow.
* **Appointment reminders** (`services/appointment_reminders.py`, migration `20261123000001_clinic_schedule.sql`). Every 30 minutes, and only between 17:00 and 20:00 India time, each confirmed appointment for tomorrow gets one generic push notice (no name, no clinic, no health detail). It is marked as reminded before the notice is sent, so it never repeats. `ADVISORAI_APPOINTMENT_REMINDERS_ENABLED` (default true) turns it off. Assumes one backend instance.
* **Failure alerts** (`core/alerts.py`). Set `ADVISORAI_ALERT_WEBHOOK_URL` (a Slack, Teams or Google Chat incoming webhook). The team is
  told when a review ends as `failed` (either driver) or the upload sweep breaks. A message holds only a kind, a run id and a short code,
  at most one per kind every 5 minutes.
* **"Summary ready" notices from n8n runs** now work too (`orchestration/service.py: set_ended_hook`, wired in `main.py`).

## Faster re-analysis: unchanged specialists are reused
Every specialist is shown the whole case, so a new note or record changes what ALL of them are sent. That means this saves time and
money only when a review is re-run on a case that has not changed (for example an admin re-analysis after a fix with the person's
data untouched); it does nothing when new information arrives, which is the right behaviour. Each specialist now records a fingerprint (SHA-256) of everything it was sent: the shared rules, every prompt segment in order, the answer
schema, the tier, the exact model id and the specialist's own version (`orchestration/reuse.py`, stored as the `specialist_input`
artifact; no migration, the artifact kind is open). On the next review of the same case, a specialist whose fingerprint is identical
reuses its stored answer from the baseline run with no model call.

It is safe by construction and checked every time:
* any change at all (a note, a new record, a changed prompt, lesson, knowledge pack, or model) is a different fingerprint, so a fresh call;
* only a usable stored answer (`ok`, with a report) is reused; an unavailable, skipped or failed one never is;
* the reused answer is re-bound to the new run, then goes through the same strict validator and safety lint as a fresh one; if either
  finds anything, the model is asked as usual;
* the **medication specialist is never reused**; it is always read fresh;
* only the immediate baseline run is read. The database already limits a run to its own baseline's records; checked on PostgreSQL 16:
  the system role reads the baseline's records and nothing from an unrelated finished run.
It is a saving, not a dependency: if the lookup or the save fails, the model is asked as usual. Watch the log lines `specialist_reused`
and `specialist_reuse_refused` to see how often it applies. How much time it saves on a live run has not been measured here (no model
key). A re-analysis with a note, or after a record is added, reuses none (tested).

## The Health Book (replaces "Progress over time")
One place for everything a person's finished reports say about them. `GET /api/v1/people/{person_id}/health-book?lang=en|hi|hinglish`
(`casemodel/healthbook.py`; the earlier `/trends` route is gone, it is now the "trends" part of this one). It holds:
* **For your next doctor visit**: how many questions are still not asked in each case (with a link to them), the tests the records asked for
  that no record shows as done, and the medicines the records name, each with the date of the report that names it. A medicine line says it
  is what the records say and may not be what is taken today.
* **How your test results moved**: the same lab value across reports (two or more different dates, same unit), with the laboratory's PRINTED
  range as a band. The sentence says only what the number did and where it sits against that range, in English, Hindi or Hinglish, with the
  date written the human way ("12 May 2026"). It never says better or worse and points to the doctor.
* **What happened, and when**: every dated item of every report, newest first, grouped by year, each linking to its case.
It is put together by plain code from reports already stored (no model call, no new reading of any document). Row-level security decides which
reports are read; the response is `no-store`. It shows results only: no source ids, no step names, nothing about how a review was made
(a test checks this), and no advice. It is in the side menu ("Health book") and under each person in Profile, and works in the packed app.

## Listen
The short result on the result screen has a **Listen** button that reads the on-screen result and the questions for the doctor aloud
(`features/speech/speak.ts`). Privacy rule: only a voice that runs ON THE DEVICE is ever used; the browser's "online" voices, which send
the text to a server, are ignored. If the device has no on-device voice for the report's language the button is not shown at all. Nothing is
recorded or sent. Reading stops when the screen is hidden or left.

## A scan is compared under its own name
The second-opinion comparison named a scan row after one record's whole sentence, so the two records' readings of the same study (for example
two angiograms with different percentages) did not line up. A scan row is now named after the study ("Angiogram", "MRI of the lumbar spine"),
with both sentences quoted underneath. Evaluation `comparison_expected_relationships` 0.89 to 1.00.

## Missing Records: what to collect before the next visit
Most second opinions stall on incomplete papers: a scan's report without its images, images without their report, a test the record says
was advised but whose result was never collected, medicines mentioned with no prescription. The rule engine already finds these gaps
(R05, R06) and the image/report pairing is new code (`casemodel/requests.py`); both now turn into a short list of **records to ask a
hospital or lab for** (never a diagnosis, never a treatment suggestion), in the report's language, each once.
* On the case's own report page: a "Records worth collecting" card (`dashboard/simple-view.tsx: MissingRecords`), with one action that
  copies the numbered list or opens the device's share sheet (`components/shared/record-request-list.tsx`).
* In the Health Book: the same list across every one of the person's cases, each record once from the newest case that names it
  (`casemodel/healthbook.py: to_collect`), with the same copy/share action.
* Safety: every generated line is run through the same safety lint as any other patient-facing text before it is returned, even though
  the templates are fixed and the only variable part is a phrase already lint-checked as part of the rule's own gap text.
* No migration: `Gap.ask` and `record_requests` are fields on the existing in-memory case model and the existing `jsonb` report payload.

## Doctor share link, and a doctor's feedback
A patient can hand their finished case report to any doctor with no login and no app install: "Send a link to your doctor"
on the Result page (`components/report/doctor-link-panel.tsx`) creates a secure, random, expiring link (default 14 days;
an optional view cap; revocable at any time), and the doctor opens it at a plain `/shared/{token}` page
(`app/shared/[token]/page.tsx`) that shows exactly the dashboard the patient sees, frozen at the review the link names.
The owner's own create/list/revoke run on their normal RLS session; resolving the token and recording feedback run on the
system path (migration `20261112000001_case_share_links.sql`, `SystemOperation.CASE_SHARE`), since the person opening the
link has never signed in. A resolve failure (revoked, expired, over its view cap, or never existed) always answers the
same generic 404 — no oracle for which reason. After viewing, the doctor can leave one anonymous rating (accurate / needs
correction / not useful, with an optional note); no name or contact detail is ever collected, and the link's owner never
learns who opened it. This is the frictionless, doctor-facing wedge the business layer below builds on: real accuracy
signal from real doctors, with nothing for a hospital's IT department to approve.

## Partner/referral codes (the business layer for hospital and clinic tie-ups)
A hospital or clinic hands out one short code; a patient who enters it, once, ever, on their account gets a bonus of free
reports, and the partner never sees who redeemed it — only an aggregate count. This is the literal tie-up mechanism: a
hospital's reason to tell its patients about Rohini AI (their patients get a free report) and the product owner's own
number to put in front of the next hospital ("N patients signed up via Apollo"). Migration
`20261117000001_partner_codes.sql` adds `partners` (one row per code) and `partner_redemptions` (one row per account,
ever — its primary key is the account id, so redeeming a second code is refused at the database, not just in the app).
Checking a code (`POST /partners/check`) and redeeming one (`POST /partners/redeem`) run on the system path
(`SystemOperation.PARTNERS`); redeeming grants its bonus through the existing credit ledger (`credits_apply`, reason
`partner_bonus`), so a retried redemption of the same account never double-grants. Administering partners
(create / switch off / list with redemption counts) also runs on the system path, but who may call those three is
decided in the API layer, the same administrator check already used by `/admin/credits/*` — never by the database
grant itself. On the account side, "Have a partner code?" sits collapsed under the reports sheet
(`components/credits/partner-code-form.tsx`); applying a code shows the bonus and the new balance in one line, in the
account's own language.

## Partner discovery and lead tracking: the money side of a tie-up
A referral code alone does not work as the sole pitch in the Indian market: a hospital or doctor needs a
reason in rupees and in patient volume, not just goodwill. Migration `20261118000001_partner_discovery.sql`
turns the same `partners` table into a location-based directory and adds the billing primitive a monetized
tie-up needs:
* **Location fields** (`kind`, `city`, `lat`/`lng`, `specialty`, `phone`, `booking_url`) and a **`featured`**
  flag — a paid placement that ranks a partner first in "near you" results, the recurring-revenue half of the
  model (a monthly placement fee, like a sponsored listing).
* **`partners_nearby(lat, lng, radius_km, limit)`**: a plain haversine nearest-match query, featured partners
  first, then by distance. No model call, so this costs nothing from the AI usage budget — verified against a
  real PostgreSQL 16 instance with partners placed at real Bengaluru/Mysuru coordinates (correct ranking,
  correct radius exclusion, correct behaviour at the clamp).
* **`partner_leads`**: one row per tap on a partner's card (call, directions, booking). This is the pay-per-lead
  half of the model — exactly what a hospital's marketing budget already understands from Practo/JustDial — and
  `admin_partner_leads_summary()` turns it into the aggregate count a monthly invoice or a renewal pitch needs,
  never a per-account read.
* Frontend: a new, standalone "Find care near you" screen (`/nearby`, reached only from a new sidebar entry so
  it never touches the Home chat box or any existing screen). An opt-in location prompt — nothing is read
  before the person taps "Show nearby care" — then a distance-sorted list with Call / Directions / Book
  buttons, each firing the matching lead; denied or unavailable location falls back to a sensible default area
  rather than showing nothing (the same choice a food-delivery app makes) with the fallback stated to the
  person. A "viewed" lead is recorded once per card the first time it renders.
* The business model sketched here — pay-per-lead billing — was **superseded** by the flat-subscription model
  below before anything in this section ever shipped as a bill. `partner_leads` and `admin_partner_leads_summary`
  stayed exactly as built: the data is still useful, just repurposed as usage evidence, never a charge.

## Partner subscriptions: the business model, rebuilt
Pay-per-lead billing for patient referrals turned out to be the wrong model for India, on reflection before any
hospital ever saw a bill: the NMC's Code of Medical Ethics treats a per-patient referral payment as "cut
practice," a hospital has no way to verify a "lead" count it is billed on, and it was exactly the Practo/JustDial
playbook, not a differentiated pitch. Migration `20261119000001_partner_subscriptions.sql` replaces it with a
flat-fee SaaS model built on tech already shipped (the Health Book and Doctor Share Link, which let a doctor open
a patient already briefed instead of re-taking the history):
* **`subscription_tier`** (`solo_doctor` / `clinic` / `hospital`), **`subscription_status`**
  (`trial` / `active` / `cancelled`), **`monthly_price_inr`** and **`trial_ends_at`** on `partners`. Every new
  partner opens on a 60-day free trial (`admin_partner_create`'s new default), never billed, never featured.
* **`admin_partner_set_subscription(partner_id, tier, price, status)`** moves a partner onto, or off, a paid
  plan. `featured` is never set directly any more: it is a *consequence* of being on the Hospital tier with an
  `active` subscription, kept in sync by this one function — a cancelled or downgraded partner cannot keep top
  ranking by accident. Verified against a real PostgreSQL 16 instance: create → trial, unfeatured, unbilled;
  upgrade to Hospital + active → featured flips on; cancel → featured flips off even though the tier is
  unchanged; an invalid tier or status is rejected; RLS still locks the table out for `authenticated`.
* `admin_partner_list` and `admin_partner_leads_summary` now also carry the subscription columns, so the same
  usage counts (`viewed`/`called`/`directions`/`booked`) read as the ROI a partner sees on their own dashboard
  before they ever pay, not a billing dispute waiting to happen.
* `POST /admin/partners` opens a trial on a chosen tier; `PUT /admin/partners/{id}/subscription` is the new
  endpoint that prices and activates or cancels it. Both admin-only, same gate as `/admin/credits/*`.
* No frontend change: `/partners/nearby` and `/partners/{id}/lead` are unchanged in shape, so the patient-facing
  "Find care near you" screen keeps working exactly as it did — only how a hospital is billed changed, not what
  a patient sees.

## The clinic workspace: the doctor side of a tie-up
A clinic that pays for the tool needs somewhere to use it, and a patient needs a way to hand it a case. Migration
`20261120000001_clinic_workspace.sql` and the screens on top of it:
* **One free trial, once.** Every partner opens on a **30-day** trial (was 60), at creation. `admin_partner_set_subscription`
  can no longer put a partner back on a trial: a partner that has paid, or cancelled, never gets a second free period.
* **`partner_members`**: which accounts belong to which clinic, added by an administrator by email
  (`PUT /admin/partners/{id}/members`); nobody can add themselves. A clinic's members use the normal app login.
* **Patients send, clinics receive.** `/send/{clinic code}` shows a patient their own finished cases and sends the one
  they choose (`POST /clinic/send`). It is stored as a share link with a `partner_id` and a token nobody holds (only
  its hash is kept), so it can only be opened from that clinic's inbox, never from outside, and never shows in the
  patient's own list of links. A clinic that is not taking cases (switched off, cancelled, or trial over) answers the
  same plain "not found" as a code that never existed.
* **The clinic's workspace** (`/clinic`, a sidebar entry that appears only for members): trial days left or plan
  status, cases received and opened in the last 30 days, an **estimate** of minutes saved (about 2 minutes of
  history-taking per case a doctor opened, labelled as an estimate on screen), the patient link with Copy and
  WhatsApp share, and the inbox. The inbox list carries no patient detail; opening a case shows the same report the
  patient sees. A non-member gets zero rows from the database and a plain 404 from the API.
* Verified against a real PostgreSQL 16 instance (30-day trial; no second trial; member add is case-insensitive;
  a patient's send is idempotent and an unknown code is `false`, not an error; an outsider sees nothing; a member's
  inbox, open and stats; a cancelled or expired partner stops accepting; the rollback script and a clean re-apply),
  plus 21 API tests and 20 frontend tests, a live browser walk-through of send, inbox and open, and the full suites.
* **There is no website, only the Android app.** So the clinic link is NOT a web page: it is the app's Google Play
  address (`https://play.google.com/store/apps/details?id=ai.rohini.app&referrer=clinic=CODE`), shown beside the clinic's
  short code. A patient scans the QR (or taps the WhatsApp link), installs the app, opens "Send to a clinic"
  (`/send`, linked from the nearby-care screen) and types the code. The Play address works for the public only once
  the app is published; during closed testing only opted-in testers can open it. Reading the clinic code from the
  Play install referrer on first launch (so a new install skips typing) is not built: it needs a small native
  Android plugin that cannot be built or tested here.
* **The doctor share link needed a web page too.** It built its address from the page's own origin, which inside the
  app is the phone's `https://localhost`, so every link it produced was dead. The section is now hidden inside the
  app. It returns by setting `NEXT_PUBLIC_PUBLIC_WEB_ORIGIN` to a real https origin that serves the `/shared/{token}`
  page (a small hosted page is the one thing a doctor with no app can open).
* **QR code and print sign.** The clinic's Play link is drawn as a QR code, with a "Print sign" button.
  The encoder (`src/lib/qr.ts`, about 300 lines, no new dependency) was written in-house because installing a
  package was declined. It is tested against the standard's published Reed-Solomon, format and version values and
  against an independent decoder across versions 1 to 10, but there is no scanner on the build machine, so the screen
  tells the clinic to scan it once with a phone before printing.
* **Not built yet:** the "Verified partner" badge, and billing (a partner's plan is moved by an administrator;
  online billing waits for the pilot to show who actually pays).

## Safety for the people using the directory, and consent
Migration `20261121000001_clinic_safety.sql`. A tie-up must never turn into a complaint against Rohini AI, and a
patient sending health information is asked first:
* **Report a problem** on every nearby-care card (nobody answered, wrong details, closed, other). One report per
  account per listing; **three different accounts within 30 days hide it** from "near you" until an administrator
  has looked and cleared it (`DELETE /admin/partners/{id}/reports`). The partner's subscription is untouched. The
  risk is deliberate mass-reporting of a rival, which is why a person, not the system, clears a hidden listing.
* **Verified phone.** A partner with a phone number appears in nearby care only after an administrator confirms the
  number answers (`PUT /admin/partners/{id}/phone-verified`). A partner with no phone is unaffected.
* **Consent.** Sending a case to a clinic needs an explicit tick ("I agree to send this case, which contains my
  health information, to {clinic}"); the API refuses anything else and the consent time is stored on the link
  (DPDP Act 2023).
* **A label the patient types** (a name or phone ending, optional) so reception can match a case to the person at
  the desk. Only what they type is shared; nothing is read from their account.
* Verified against real PostgreSQL 16: an unverified phone is not listed; one report per account; hidden at three;
  an unknown listing returns false; clearing relists it; no consent (false or null) is refused; the label is
  trimmed and shown in the inbox; the rollback and a clean re-apply.

## Evaluation ratchet
`evals/gates.yaml` floors raised for `uncertainty_preservation`, `contradiction_preservation`, `question_coverage.medication_issues` and
`comparison_expected_relationships` to 1.0.

## Not done, and why
* Evidence gaps do not each become a question: the report keeps at most 5 (hard 6) questions by product decision.
* Specialist routing triggers (`registry/signals.yaml`, `review_status: starter_unreviewed`) are clinical content; they are not changed
  without a clinician.
* Reuse across different cases or after a restart of anything but the stored baseline: not done; only the baseline run of the same case.
* A cross-case cache of image readings: the stored reading carries ids that would need re-binding; not worth the risk without a live
  model to check it.
* Still needs people or devices this environment does not have: clinician review of the registries and gold cases, a native-speaker review
  of the Hindi and Hinglish wording, a push-notification run on a real phone, a live payment test, and a live-model run.
