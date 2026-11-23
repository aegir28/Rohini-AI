# Rohini AI: 90-day plan (2026-11-23 to 2027-02-21)

Built on `docs/strategy/product-direction.md` and `lessons-from-practo-and-doctronic.md`, the owner's existing
decisions. Nothing here overrides them; this turns them into a sequence with owners.

## 1. Where we really are (facts from the repo, 2026-11-23)

* Built: patient app (Android, version 15 / 1.0.8), backend, report pipeline with 51 specialists, family profiles,
  credits (Free 1, ₹99 single, ₹499 for 3, ₹1,399 for 10), partner codes, clinic workspace, schedule, "Today",
  reminders, one-tap handoff.
* **Not allowed yet:** real patients. `registry/release_gates.yaml` holds 3 BLOCKED/EXTERNAL gates that matter
  most: OpenAI zero-data-retention approval, legal and regulatory review, retention/deletion/backup review.
  Privacy policy and deletion page exist but carry `[LAWYER REVIEW]` marks.
* Not proven: clinical accuracy (no clinician has validated reports), Play billing, Google sign-in on a real phone,
  custom SMTP, live cost per case.
* Brand: The Instagram account (renamed `therohiniai`, originally `ai.rohinicorp`) was **permanently disabled** on 2026-11-18; appeal drafted in `playbooks/instagram-appeal.md`. X `@therohiniai` is live (created
  the same week). Udyam registered 2026-11-18.

## 2. CEO decision: sequence, not sprawl

**We do not market to patients until the trust gates close.** Marketing a health product to the public while it is
legally synthetic-only is the fastest way to lose the brand. So the next 90 days build supply (clinics) and trust
(gates, doctors, honest numbers) first, with patient marketing only as a closed, small test.

Three priorities (rule of three):

1. **Close the trust gates** (compliance-trust + founder + counsel).
2. **Build the Indore clinic pipeline and run a 10-clinic pilot** (clinic-partnerships).
3. **Measure the unit economics and accuracy honestly** (finance-analytics + clinical-quality).

Everything else (ABHA, voice notes, pharmacy, diagnostics) waits.

## 3. Timeline

### Days 1 to 14: foundation
| Owner | Work |
| --- | --- |
| Founder | Items in `founder-queue.md` (Instagram appeal, lawyer, Play upload key, Supabase paid plan, provider ZDR) |
| compliance-trust | Gate closure plan; lawyer brief refreshed; audit every public surface for claims (store listing, privacy page, X bio) |
| finance-analytics | Measure AI cost per case on synthetic cases (tokens per case about 223k per `PROGRESS.md`); pricing sheet; GST and Udyam compliance calendar |
| clinic-partnerships | Research 40 Indore clinics and small hospitals (GPs, physicians, diabetes, cardiology, paediatrics first: chronic, repeat-visit); score them; draft 15 warm-intro messages |
| engineering | Close the v15 phone-test list (`docs/app-test-checklist.md`); no new features until it passes (owner's rule) |
| growth-content | Brand kit, bio and pinned-post copy for X, appeal text for Instagram, clinic QR sign layout |

### Days 15 to 45: closed test and first conversations
* Play **closed test**: 12+ testers for 14 days (current rule, confirm). Testers use fictional data only.
* Founder (not a bot) visits or calls the first 10 clinics using bot-prepared scripts. Phone-verify and
  registration-check each, as in `docs/launch/clinic-onboarding.md`.
* clinical-quality drafts the reviewer-doctor spec and an accuracy baseline plan; publishes nothing.
* engineering: WhatsApp/SMS reminder design (cost budgeted first, per the strategy risks list).

### Days 46 to 90: pilot, only if gates are closed
* If counsel and provider gates are closed: onboard up to 10 clinics on the existing 30-day trial. Measure weekly:
  clinics active, requests answered within a day, no-show rate, minutes saved per case opened.
* If gates are **not** closed: keep clinics on a non-health-data pilot (schedule and reminders only) or pause; do
  not open real records. This is a hard stop, not a judgement call.
* Decide on clinic paid plan only after ten clinics use the schedule weekly (existing strategy step 5).

## 4. Tie-up plan (partners)

| Partner type | Why | Approach | Never |
| --- | --- | --- | --- |
| Independent clinics (Indore) | Daily-use Today/reminders tool = Practo's durable model | Founder-led, 30-day trial, QR sign, flat subscription | Per-patient fee, commission, selling leads |
| Diagnostic labs | Patients arrive with reports; labs want repeat visits | Offer QR/handoff after clinics work; no data sharing without consent | Paying for referrals (ethics and legal) |
| Doctor-reviewers | Powers "Doctor check", the trust moat | Contracted, paid per review, lawyer-drafted | Using doctor names/photos in marketing without written consent |
| Platform/data (ABDM/ABHA) | Removes upload friction | Register as an entity once legally ready | Any claim of ABDM integration before it exists |
| Medical associations / IMA branches | Credibility | Invite to review the product honestly | Implied endorsement |

## 5. Marketing plan (guardrailed: see `playbooks/marketing-guardrails.md`)

* **Positioning (existing):** "Before you take a second opinion, know exactly what to ask." Preparation, not diagnosis.
* **Now (days 1 to 45):** B2B-first and low volume. X: build-in-public posts about the problem (patients arrive
  unprepared), the safety stance, and the clinic tool, in English and Hindi. No health advice content. Instagram:
  appeal the ban through Meta's official form (founder); do not recreate accounts to dodge it, that risks a permanent
  platform strike. Use LinkedIn and X in the meantime.
* **Clinic-side loop:** each clinic displays a QR sign; patients arriving with a prepared report are the free
  acquisition channel. No ad spend until cost per case and conversion are measured.
* **Later (only after gates):** Play listing, short Hindi explainers, family-health content from verified clinic
  partners. Paid ads only with a founder-approved budget.
* **Proof assets we may publish, once measured:** minutes saved per case opened; reminder no-show change; our own
  eval results with method and limits stated.

## 6. Finance and pricing

* Current prices are the owner's: ₹99 / ₹499 / ₹1,399 for patients (GST included); clinic plan placeholder ₹1,999 per
  month after the 30-day trial (the figure used in `docs/launch/clinic-onboarding.md`; owner to confirm).
* Unknowns that decide viability: AI cost per report versus ₹99 net of GST and store fees; reminder channel cost
  per message. finance-analytics measures both before any scaling or ad spend.
* No external spend by any bot. Founder approves each payment.

## 7. Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Marketing before legal clearance | Hard rule above; compliance-trust audits claims weekly |
| "AI doctor" perception / medical-ethics rules on doctors endorsing | Never use the phrase; no doctor endorsement without written consent and counsel |
| Two-sided cold start | One city, ten clinics, founder-led |
| Instagram ban signals platform fragility | Diversify to X, LinkedIn, WhatsApp channels, our own site |
| Unit economics | Measure cost per case in week 1; adjust pricing or model tier before launch |
| Over-reliance on bots | Red-level approvals; weekly founder note; decision log |

## 8. KPIs (measured only)

Week 1 to 6: gates closed (of 3), clinics researched/contacted/verified, closed-test testers, AI cost per case.
Week 7 to 12: clinics active weekly, requests answered within a day, no-show rate, minutes saved per case opened,
Play crash-free sessions. No vanity metrics; no patient-count targets until gates close.
