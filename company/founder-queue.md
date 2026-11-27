# Founder queue (only you can do these), in priority order

Updated by chief-of-staff. Tick when done and note the date.

0. [ ] **Doctor validation (new top priority).** Read `company/doctor-validation/`, approve the protocol, engage counsel for the
   reviewer agreement, then personally contact 5 to 8 registered doctors using `outreach-draft.md`. Bots verify and prepare;
   they do not contact anyone.
1. [x] **Instagram.** Founder re-created the account as `@ai.rohinicorp` (2026-11-23). Keep it low-risk: no rapid username changes, no
   automation, no mass follows, no health claims. Old appeal is optional now.
1b. [ ] (old item, superseded) **Instagram.** The account that held `ai.rohinicorp` was permanently disabled on 2026-11-18 (it had been renamed to
   `therohiniai` on 2026-11-15; Meta's email says it "still doesn't follow our Community Standards").
   Appeal via the in-app/Help Center appeal flow with the email on file. Do **not** open a new account on the same email
   or phone until the appeal is answered. Appeal text: `playbooks/instagram-appeal.md`.
2. [ ] **Lawyer.** Engage counsel for: legal/regulatory review, DPDP consent and notice, retention/deletion/backup,
   doctor-endorsement rules. Brief is drafted by compliance-trust.
3. [ ] **AI provider ZDR evidence.** Get the written zero-data-retention record from the provider and file it
   (`docs/production-readiness/16-openai-zdr-evidence-record.md` lists what is missing).
4. [ ] **Supabase paid plan** (needed before real data) and a separate non-production backend (`preview_backend_isolation`).
5. [ ] **Play Console**: upload key, closed test with 12+ testers using fictional data, health declaration.
6. [ ] **Approve or edit** the first 15 clinic outreach drafts (when clinic-partnerships delivers them). Nothing is sent
   without your yes.
7. [ ] **Confirm the clinic plan price** (placeholder ₹1,999 per month after the 30-day trial).
8. [ ] **Security hygiene.** Google Account alert (2026-11-23): Claude was granted Gmail, Calendar and Drive access on
   `ai.rohinicorp@gmail.com`. If that was you, nothing to do. Turn on 2-step verification for this mailbox if it is not on.
9. [ ] **Decide** whether the X handle should change to match Instagram `ai.rohinicorp`.

## Added 2026-11-23 from the legal workspace (`company/legal/`)
10. [ ] **Send counsel the brief** (`legal/lawyer-brief.md`, 49 questions; attachments in `legal/documents-to-send-counsel.md`).
11. [ ] **Paste the live X and Instagram bio text** so the claims audit can be completed (a safe bio is drafted in `legal/claims-audit.md`).
12. [ ] **Decide** whether engineering may fix the app wording flagged in `legal/claims-audit.md` (e.g. "51 specialist doctors review your case", "AI Interim Doctor", Play listing inviting real records). Code is green on a branch; merging stays red.
13. [ ] **Confirm facts only you know:** which AI provider is live (render.yaml says OpenAI, docs say Gemini), entity form (sole proprietorship?), registered address (privacy page says Bengaluru; Udyam is Madhya Pradesh), trademark search for "Rohini AI".

## Added 2026-11-23 from the content bot (`company/content/`)
14. [ ] **Content decisions** (full list at the end of the content bot report; key ones): show the company email and name Indore publicly? Comfortable posting that we audited our own wording? Which HOLD-FACT posts are true on the day (doctor-review process, clinic conversations)? One or both "what we will not do" posts? Is "message us" an acceptable clinic call to action?
15. [ ] **QR sign:** do not print or place any sign yet. The app's QR points to the Play listing, and a waiting-room sign would invite real patients while real data is barred.
16. [ ] **Posts must not show** the old "Interim Doctor" label or "51 specialist doctors" text: use a build from branch `claude/claims-wording-fix` or a drawn mock.

## Added 2026-11-23 from the finance bot (`company/finance.md`)
17. [ ] **Answer these so the model is real:** which AI provider is live (Luna or Gemini)? Is the ₹1,999 clinic plan GST-inclusive? Entity form, GST registration, TAN? Cash balance and monthly budget (for runway)? Doctor-reviewer fee per review? Which Google Play fee tier does your Play Console show?
18. [ ] **Product decision:** must "all 51 specialists on every case" stay the promise, or can the routed plan (about 60 to 75% cheaper) be the default? Stronger models on all 51 would lose money at ₹99.
19. [ ] **Approve a measurement run** (about 40 synthetic cases, with a ₹ ceiling) once a provider key and the data-retention evidence exist.

## Added 2026-11-23: outreach batch 1 blocked on contacts
20. [ ] **Call or visit clinics 1, 2, 3 and 13 first** (solo clinics, highest scores; numbers are on their Google Maps listing). Say who you are, ask for a business email and 15 minutes, and write down the email with the date. Then tell me and I send the intro email the same day. Full list and recommended action per clinic: `company/outreach-batch-1.md`. Possible duplicates: rows 5/6 and 11/18; row 12 is hospital-affiliated, approach the hospital.

## Added 2026-11-23 from the router fix (branch `claude/router-recall-fix`, not merged)
21. [ ] **Review the router branch** (merge stays yours). Decide on its cost side effect: scripted cost baseline up about 25% (11 to 13 calls) because radiology now takes a fifth slot. Cheaper options are in `company/engineering-notes.md` section 2.
22. [ ] **Doctor review queue:** the new/changed routing word lists are `starter_unreviewed`: added cardiac wording ("heart racing", "fast heartbeat"...), removed bare "tremor" from neurology, `gi_surgery_proposed` reads only three fields, the cap ranking rule, and cardiology required in `hyperthyroid_palpitations`. Doctors should review these before any real use.

## Added 2026-11-24 from the reminder-channel bot (branch `claude/reminder-channel`, not merged)
23. [ ] **Decide whether SMS reminders are wanted at all.** Push stays the default. SMS needs DLT registration (one-off about INR 5,900 incl. GST, unverified), a sender id and approved templates; per message about INR 0.12-0.35, so about INR 24-70 a month for 200 reminders per clinic (estimates). WhatsApp is out of scope per founder. Details: `company/engineering/reminder-channel.md` on that branch.
24. [ ] **Before registering a template:** decide the STOP wording. A header-only DLT sender often cannot receive replies, so the text may need to point to in-app Settings instead. Hindi text (80 chars, likely 2 SMS parts) needs a native-speaker check and shortening.
25. [ ] **Counsel:** 8 questions on DPDP consent, TRAI/DLT, whether naming Rohini AI in an SMS discloses health information, data roles, minors. Not built yet: patient Settings screen and the real SMS gateway connection.
## Clinic billing (added 2026-11-24 by engineering)

Full list and exact steps: `company/engineering/clinic-billing.md` (sections 5 and 6). Nothing is switched on.

- [ ] Create the Play **subscription** product in Play Console (no free-trial offer) and set its price. Confirm the price (INR 1,999 is only a placeholder).
- [ ] Ask counsel: does Google Play allow selling this subscription to clinics (business users)? Which Play fee tier applies? Who issues the GST invoice? (Until answered, use manual invoices for the first clinics.)
- [ ] Ask the CA to confirm GST rate, SAC code, rounding and invoice format, then set them in the billing settings.
- [ ] Approve merging the branch and applying the migration through the manual cloud-deploy workflow (red: only you).
- [ ] Decide on the Android shell work for subscriptions (new app release) or stay on manual invoices for now.

## Added 2026-11-24 after merging PR #127 into `develop`
26. [ ] **CI is broken repo-wide, not just on this PR.** All 13 GitHub Actions checks on PR #127 failed within 1 to 5 seconds with no logs, and `develop`'s own runs (push and scheduled, since 2026-11-18) fail the same way. This looks like Actions itself (billing or spending limit, disabled runners, or a settings issue), so CI currently verifies nothing. Check Settings > Actions and Billing; until fixed, rely on local test runs.
27. [ ] **Nothing is live from this merge.** New features are flagged off; migrations (reminder `...000001`, billing `...000002`) are not applied to Supabase; Netlify publishing and Render deploys are still yours.

## Added 2026-11-24 after applying the migrations to the live database
28. [x] Billing (...000002) and reminder channel (...000001) migrations applied to the live Supabase project, in order, history recorded. Nothing is switched on: `ADVISORAI_CLINIC_BILLING_ENABLED` and the reminder flags stay off.
29. [ ] **Before turning billing on:** CA confirms price, GST rate and SAC code, then set `tax_confirmed`; create the Play subscription product (no free-trial offer) and the Pub/Sub topic; set the RTDN secret on Render; ship the Android release with subscription methods. See `company/engineering/clinic-billing.md`.
30. [ ] **Supabase advisor warnings, not new:** leaked-password protection is off (Auth settings); by-design findings for RLS-without-policy tables and signed-in-callable functions apply to the new tables too. Free plan has no backups: consider the paid plan before real data.

## Added 2026-11-24 from the inbox check
31. [ ] **Instagram `@ai.rohinicorp` is restricted again and the Meta Account is suspended.** Emails (2026-11-24): "Confirm that you're human to use your profile" (profile hidden; 180 days to confirm or it is permanently disabled), "Your Meta Account was suspended for your protection ... someone else may have accessed it", and "Did you just add a profile to your Meta Account?" These look genuine (mail.instagram.com, email.meta.com) but do not use links in emails: open the Instagram app or accountscenter.meta.com yourself and complete recovery (code, review details, new password), turn on 2-step verification, and avoid any automation or rapid changes. Until it is clear, post on X and LinkedIn only.
32. [ ] **Rajeshwari Dental email bounced.** Call the clinic or use the contact form on its site to get a working address.

## Added 2026-11-24: positioning correction (TOP PRIORITY)
33. [ ] **Confirm the USPs.** Open `company/playbooks/positioning.md`, edit the USP list (which 3 to 4 are the real ones, anything missed) and tell me. Nothing goes out until you confirm.
34. [ ] **Decide on the correction note** (`company/playbooks/clinic-outreach-v2-draft.md`, bottom): 4 clinics received the reminder-led email (Dr. Meet's, Medident, TOTALL, SEWA; the dental one bounced). Send a short correction, or leave it and send the v2 intro later. Your call.
35. [ ] Reminder-led drafts now marked as paused or needing rewrite: `company/outreach-drafts.md`, `company/website/clinic-page.md`. The content calendar and bios are being re-checked by the growth bot.

## Added 2026-11-24: launch plan (CEO)
36. [ ] **Read `company/launch/launch-readiness.md`** and approve the stages, the go/no-go checklist and the two USP bets (Confirmed Case File, Accuracy Ledger).
37. [ ] **12 closed-test testers** (friends, family, doctors you know). I will write the invite and the test script once you say go.

## Added 2026-11-24 from the Accuracy Ledger spec (`company/launch/accuracy-ledger-spec.md`, `doctor-validation-timeline.md`)
38. [ ] **Decide the poor-results policy:** publish an honest regression log, or delay the whole ledger. Selective omission is not allowed.
39. [ ] **Approve a provider key and a small budget for synthetic-data-only live-model runs.** Today every packet and every "100%" score uses a scripted stand-in; no publishable accuracy number exists.
40. [ ] **Consider a method-only first edition** (method, rubric, regression log, no doctor-rated numbers), possible around mid-January to February 2027. First full ledger realistic range: late March to April 2027 (estimate; optimistic 2027-02-22).

## Added 2026-11-24 from the launch QA audit (`company/launch/qa-report.md`: 6 P0, 13 P1, 10 P2)
41. [ ] **Founder-only blockers (P0):** (a) host the privacy policy and deletion page at a public URL and fill the support email, grievance officer and `[OWNER: ...]` placeholders; (b) test the release build, Google/email sign-in, Play billing and push on a REAL phone (closed test); (c) rehearse account deletion and backup restore against a copy of the database (never run yet); (d) confirm the Play Data safety and content-rating answers (they currently contradict the manifest: location, push, billing).
42. [ ] **Hosting:** Render and Supabase are on free tiers (last measured run took 299 s against a 300 s limit and ended partial; no automatic backups). Decide on paid plans before real users.
43. [ ] **Engineering is fixing the code-side defects on branches** (first-run fictional-data notice, invite-only list and kill switch, rate-limit and free-report abuse, Hindi error messages, stale release text). Review and merge are yours.

## Added 2026-11-24 from the abuse-and-monitoring branch (`claude/abuse-and-monitoring`, not merged)
44. [ ] **Set up monitoring (free, 15 minutes):** an uptime monitor on `https://<backend>/api/v1/health/ready` that alerts on non-200; an incoming webhook (Slack, Discord, Google Chat or Teams) set as `ADVISORAI_ALERT_WEBHOOK_URL` in Render (payment-failure and bad-webhook-signature alerts use it).
45. [ ] **Optional error tracker** (`ADVISORAI_ERROR_TRACKER_DSN`): needs a follow-up PR adding `sentry_sdk` and counsel's view first, because it becomes a sub-processor.
46. [ ] **After that branch is merged and deployed:** run the proxy check once (31 requests with a forged X-Forwarded-For to `/api/v1/shared/test`; expect 429 on the 31st) to confirm Render's address handling. Never set `FORWARDED_ALLOW_IPS` to `*`.
47. [ ] **Open security item (pre-existing):** the request log writes full paths, so share-link tokens (`/api/v1/shared/{token}`) reach the logs. Redact that segment; I will assign it to engineering.
48. [ ] **Counsel:** the re-signup free-report problem (a keyed-hash option) is in `company/engineering/abuse-controls.md`. Migration `20261126000001_partner_code_limits.sql` has never run on any database.
## Launch safety fixes (added 2026-11-24 by engineering, branch `claude/launch-safety-fixes`, not merged)

Full detail: `company/engineering/launch-safety-fixes.md`.

- [ ] **Decide the tester list**, then set in the Render dashboard: `ADVISORAI_INVITE_USER_IDS` and/or `ADVISORAI_INVITE_EMAILS`, then `ADVISORAI_INVITE_ONLY=true`. Emails are only safe if Supabase email confirmation is on. Do this before any outside tester (red: it changes who can use the product).
- [ ] **Know the kill switch:** `ADVISORAI_NEW_CASES_ENABLED=false` in Render pauses new cases, uploads and new analyses; saved records stay readable.
- [ ] **Per feature, choose for the Play build: location (Nearby), push, Play Billing** (`docs/launch/play-data-safety.md` section 2). Keep and declare, or remove the permission. The forms must match the uploaded build.
- [ ] **Answer in Play Console** every item marked `[FOUNDER CONFIRM IN PLAY CONSOLE]` in `play-data-safety.md` and `play-content-rating.md`, and check on a phone each line of the new "What's new" in `play-store-listing.md`.
- [ ] **Counsel:** is the consent sentence ("This is a test version: I will add only sample, fictional records") acceptable, does it need a new consent version, and does clinic sharing count as "shared" in the Data safety form.
- [ ] **Check Render's request logs:** do they keep URL query strings? (Nearby sends latitude and longitude in the query; decides the "ephemeral" answer for Location.)
- [ ] **Native-speaker check** of the new Hindi texts (error messages, test-version notice, consent sentence, What's new).
- [ ] Approve merging the branch (red: only you).
## Added 2026-11-24 from Confirmed Case File v0 (`company/engineering/confirmed-case-file.md`)
- [ ] **Counsel questions** (section 5 of that file): doctor confirming facts vs endorsement, retention of doctors' answers, children's data, use of corrections to improve reading. Decide whether to add them to the lawyer brief. The feature stays OFF until then. Merging and applying the migration (`20261126000002`, run its pgTAP test on a throwaway database first) are red.

## Added 2026-11-24 from the competitor research (`company/strategy/borrow-and-differentiate.md`)
49. [ ] **Approve the next green builds:** Clinical Safety Case v1; Parrotlet-v baseline benchmark on our gold set (Apache-2.0 only); on-device redaction design spike (the most promising NEW USP: names and identifiers removed on the phone before upload). Say go and I start them on branches.
50. [ ] Note: Eka Care is the real threat (could ship a patient "prepare for visit" feature in about 3 to 6 months, my estimate). Speed to clinic partners and trust evidence matter more than features.

## Added 2026-11-26 from the Clinical Safety Case (`company/launch/clinical-safety-case.md`: 17 hazards, 50 open actions)
51. [ ] **Real safety gaps found in the controls (engineering can fix on a branch; say go):** (a) the urgent-help check at case creation is English-only and runs on the client, the server does not refuse a case if it was skipped; (b) `registry/case_types.yaml` maps `mental_health` to default warning signs that omit self-harm; (c) the Hindi/Hinglish translation check only verifies numbers and the English lint, so a Hindi sentence that drops a negation or gives a directive would pass; (d) no "report under review" notice, no published error-report or grievance contact, no breach plan or rehearsal.
52. [ ] **Appoint a clinical lead** (a registered doctor) for the Safety Case sign-off block; also needs counsel and you. Nothing in the registry is clinically reviewed yet.

## Added 2026-11-26 from the Eka benchmark harness (branch `claude/eka-baseline-benchmark`, not merged)
53. [ ] **Decide whether to run it.** Eka's model is 11 GB and needs a GPU with about 12 GB VRAM and about 12 GB disk (one-off rental, spending is red; no paid API or key needed). The harness and scorer are ready. Until then there is NO Eka-versus-ours result and none may be quoted. Also read Google's Gemma Prohibited Use Policy before any commercial use of that model.

## Added 2026-11-26 from the on-device redaction spike (branch `claude/redaction-spike`, not merged)
54. [ ] **Recommendation: build narrow, in stages; never promise "names removed".** v1 (about 3 weeks, estimate): on-device rules for typed text and digital-PDF text, a "what we hid" review screen, server step kept as a second layer; photo redaction later (about 6 to 8 weeks total, needs a plugin and real low-end phone tests). Prototype pin: 47 of 50 invented identifiers removed, 0 of 51 clinical strings damaged (n=20 invented documents; regression pin, NOT accuracy). Say go to build v1.
55. [ ] **Real blocker for real data:** photos go to the AI vision model as raw images with no OCR and no scrubbing. Server-side text removal does nothing for them. The lawyer brief and Play data-safety text were wrong about this and are now corrected; if the old brief was shared with anyone, tell them.
56. [ ] Confirm with counsel the wording rule and whether doctor names are redacted by default (the prototype redacts them).

## Added 2026-11-26 from the safety fixes (branch `claude/safety-fixes`, not merged)
57. [ ] **Review and merge `claude/safety-fixes`:** server-side urgent-help check at case creation (English, Hindi, Hinglish; red flag returns 422 and creates no case), self-harm warning signs for mental_health (draft), negation and directive checks for Hindi translations, support contact setting, chat pause, incident runbook draft. Backend 4714 passed; the 2 failures were outside it (one is the known routing-precision test; the other, a false "key shape" match on research-file URLs, is fixed on the session branch).
58. [ ] **A native-Hindi-speaking clinician must review** the Hindi/Hinglish phrase lists ("mar jaun" can be a figure of speech; breathlessness can be exertional), and a doctor must review the mental_health signs and the "do not stay alone" wording and whether stopping at creation is right. Verify helpline 14416 and approve any others; set `NEXT_PUBLIC_SUPPORT_CONTACT`; counsel reviews runbook sections 4 to 6.
49. [ ] **Safety fixes review** (`company/engineering/safety-fixes.md`, branch `claude/safety-fixes`): (a) TODO-HELPLINES: verify the Tele-MANAS 14416 number the app already shows and approve any other official Indian helplines (none were invented); (b) a registered doctor, ideally a native Hindi speaker, to review the Hindi/Hinglish phrase lists and the `mental_health` warning signs (all `draft`); (c) set `NEXT_PUBLIC_SUPPORT_CONTACT` to an address you monitor; (d) counsel to confirm `company/engineering/incident-runbook.md` sections 4 to 6; (e) decide on merging. Nothing was merged or deployed.

## Added 2026-11-27 from the Google-only sign-in (branch `claude/google-only-signin`, not merged)
59. [ ] **Before any release with Google-only sign-in:** Supabase Auth: Google provider on with the Web OAuth client id/secret, add `ai.rohini.app://auth/callback` to Redirect URLs, consider disabling the Email provider; Google Cloud: the Web client's redirect URI must be `https://<project-ref>.supabase.co/auth/v1/callback`, consent screen "In production". Full steps: `company/engineering/google-only-signin.md`.
60. [ ] **Existing email-only users lose access** unless their Google account email matches. Run the read-only SQL in section 3 of that doc to count them; decide what to tell them.
61. [ ] **Play Console App access:** create a dedicated Gmail review account (2-step verification off), sign in once yourself and add one fictional case, paste the instructions from section 4 of the doc, test on a clean phone.
62. [ ] **Decision pending:** open beta now (honest "beta, sample records" notice) versus the full launch path (legal, provider retention evidence, photo privacy, doctor review). Production with the test notice removed and "final" wording is NOT built: the server stays in synthetic-only mode until the gates close; see decision log 2026-11-27.

## Added 2026-11-27 from the patient result screen and doctor brief (branch `claude/visit-flow-patient`, not merged)
63. [ ] **Decide: "Listen" (read aloud) on the first result screen?** The bot moved it behind "More details" to keep ONE clear button. CEO recommendation: keep a small Listen icon next to the summary, because low-literacy and Hindi-first users may rely on it.
64. [ ] **Native Hindi/Hinglish review** of the new strings (disclaimer, Book button, doctor-brief preview) and counsel/doctor wording check of "None known in your records" (means none stated, not that the patient has no allergy).

## Added 2026-11-27: Visit Flow v2 (PR #130, draft)
66. [ ] **Review PR #130**, then tell me to merge. After merging, enabling needs, in order: apply migrations `20261126000001`, `20261126000002`, `20261127000001` to `20261127000005` (backup first); deploy the backend; set `ADVISORAI_VISIT_FLOW_ENABLED` and `ADVISORAI_DOCTOR_BRIEF_ENABLED`; ship the frontend with `NEXT_PUBLIC_VISIT_FLOW_ENABLED=1`. Full steps in `company/engineering/visit-flow-final.md`.
67. [ ] **Run the real-phone test** `company/engineering/visit-flow-phone-test.md` (part D is the first Android push run ever) and have a native Hindi speaker read the new strings.
68. [ ] **Counsel:** consent `vf2.1`, children, retention, clinic note free text, reschedule, and the older clinic inbox route that returns the whole report (restrict it?).

## Added 2026-11-27 from the gate documents (`company/launch/gates/`)
69. [ ] **Send these to counsel together:** `counsel-handoff-index.md` (reading order, 10 priority questions), `consent-and-notice-draft.md`, `retention-and-deletion-draft.md`, `subprocessor-register.md`, plus `company/legal/lawyer-brief.md`. Section A5 of the consent draft (doctor sharing, vf2.1) was built without the exact vf2.1 strings and must be reconciled before counsel sees it (CEO action).
70. [ ] **Send `zdr-request-pack.md` to the AI provider** and file the written reply outside git. First decide which provider is live (render.yaml says OpenAI Chat Completions; docs say Gemini).
71. [ ] **Fix facts that contradict the code:** the privacy policy and provider docs say original files and images are never sent, but photos ARE sent as base64 images (allowed only in synthetic-only mode); the Free Supabase plan has no scheduled backups (the "about 30 days" claim is unsupported); GitHub holds age-encrypted production dumps (a processor, added to the register); the privacy policy address is Bengaluru but Udyam is Madhya Pradesh; the sign-up consent is one tick and does not cover data collection, the AI provider, children or sharing; "Remove person" keeps their earlier reports.
72. [ ] **Decide:** keep child profiles until a consent mechanism exists, or remove them. And is Netlify used at all (the register marks it believed unused)?

## Added 2026-11-27 from data rights and log hygiene (branch `claude/gate-data-rights`, not merged; migration `20261127000006_data_rights.sql` not applied)
73. [ ] **Appoint a grievance officer** and set `NEXT_PUBLIC_SUPPORT_CONTACT`, `NEXT_PUBLIC_GRIEVANCE_OFFICER_NAME`, `NEXT_PUBLIC_GRIEVANCE_OFFICER_EMAIL` (the contact screen hides empty lines and invents nothing).
74. [ ] **Apply and test the data-rights migration on a scratch Supabase project first**, run `supabase/tests/database/37_data_rights.test.sql` (never run), then the 9-step phone test at the end of `company/engineering/gate-data-rights.md` (export, correction, deletion receipt, withdraw consents, grievance; English and Hindi). The deletion receipt may vanish if the layout reacts to the ended session: check on a phone.
75. [ ] **Account deletion was incomplete** (report_downloads, error_reports, sample_ratings were not erased): fixed in the migration, but old deletions left rows behind. Share-link tokens were also written to request logs; fixed in code, only effective after the next deploy, and OLD log lines may still hold tokens: review them with `company/launch/gates/log-review.md` (Render, Supabase, Netlify). Netlify access logs necessarily contain `/shared/<token>` page paths.
76. [ ] **Counsel:** retention of support tickets after account deletion; wording of the "what we keep" items on the receipt.

## Added 2026-11-27 from the security evidence and rehearsal (PR #131, draft)
77. [ ] **Review PR #131**, then tell me to merge. Migration apply order for everything still unapplied: `20261126000001`, `20261126000002`, `20261127000001` to `20261127000005` (PR #130), then `20261128000001` (data rights). Scratch project first.
78. [ ] **A security reviewer** must sign `company/launch/gates/security-scan-report.md` and run a container scan where Docker exists; decide on the two major upgrades (Next 16, `@capacitor/assets` 4). **Counsel** to rule on the `pillow-heif` GPL bundle and `gsap` licence.
79. [ ] **Run the rehearsal** (`company/launch/gates/incident-backup-rollback-runbook.md`, scripts in `scripts/rehearsal/`) on a non-production Supabase and Render and fill section 9; real backup and point-in-time restore testing needs a paid Supabase plan.
80. [ ] **Pentest:** send `pentest-scope.md` to a tester only after the test environment exists (gate 5), counsel has reviewed the engagement letter and you approve the budget.
