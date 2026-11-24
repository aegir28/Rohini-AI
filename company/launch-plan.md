# Launch plan and revenue path (CEO, 2026-11-23)

Read with `plan-90-days.md`. This file answers: when can Rohini AI earn money, from whom, and what blocks it.

## 1. The honest position
* **No patient can be charged yet.** Real patient records are barred until three gates close (provider zero-data-retention
  evidence, legal/regulatory review, retention/deletion/backup review) plus doctor validation. Billing for patients
  (Google Play, Razorpay) is built but unproven.
* **Clinics are the first revenue.** The clinic tool (Today list, hours, reminders) needs no patient health details in a
  pilot. A clinic pays a flat monthly plan after a 30-day trial (placeholder ₹1,999/month, owner to confirm).
* **Clinic billing is manual today.** Paid plans are set in SQL (`docs/launch/clinic-onboarding.md`), so the first
  payments are by invoice and bank/UPI, with GST and tax treatment confirmed by a CA first.
* Scenario arithmetic, not a forecast: 10 clinics x ₹1,999 = ₹19,990 per month before GST and costs. We have 0 clinics
  and 0 revenue today.

## 2. Stages and gates
| Stage | Goal | Gate to enter next | Owner |
| --- | --- | --- | --- |
| L0 Now to day 14 | Trust foundation: counsel engaged, claims fixed (branch `claude/claims-wording-fix`), doctor protocol approved, clinic leads verified, cost per case estimated | Founder engages counsel; founder merges the wording fix | Founder + CEO |
| L1 Day 8 to 30 | **Clinic conversations**: intro messages to verified clinics, 15-minute demos on synthetic data, no activation | 3 clinics say yes to a pilot in principle | clinic-partnerships, founder |
| L2 Day 30 to 60 | **Non-health-data clinic pilot** (schedule + reminders) for up to 10 clinics on the 30-day trial, after a counsel-approved clinic agreement and privacy text. Doctor review of reports on fictional cases runs in parallel | Clinic agreement signed off; weekly active clinics measured | Founder, counsel |
| L3 Day 45 to 90 | **First paid clinics**: convert pilots to the paid plan by invoice if the schedule is used weekly | Ten clinics use it weekly (strategy rule), price confirmed by founder, CA confirms GST | Founder, finance |
| L4 After gates close | Patient launch: Play listing live, credits on, closed test first. Real data only after all gates and doctor validation | Gates closed in writing | Founder, counsel |

## 3. Revenue paths, in order of earliest legal date
1. **Clinic subscription** (L3, earliest about day 60 to 90): flat monthly, no per-patient fee, no commission, no lead selling.
2. **Patient credits** (L4, date unknown): free first case, then ₹99 / ₹499 / ₹1,399. Whether ₹99 covers the AI cost is being measured by finance (`company/finance.md`).
3. **Doctor check add-on** (later): needs contracted reviewers and counsel.
Not allowed: paid referrals, selling patient data, ads before cost per case is known, any "AI doctor" claim.

## 4. Outreach rules (PAUSED 2026-11-24: positioning must be confirmed first, see playbooks/positioning.md)
Founder said on 2026-11-23 to start outreach. Standing approval, narrowed by the CEO for safety:
* **Who:** clinics in `clinic-tracker.md` whose name, business email (publicly listed) and registration are verified. No personal mobiles, no home addresses, nobody contacted through a directory's private channel.
* **What:** the unchanged draft from `outreach-drafts.md`: intro and demo offer only. No trial activation, no patient data, no pricing promises, no endorsement requests.
* **How:** one message per clinic from `ai.rohinicorp@gmail.com`, at most 5 per week, one follow-up after 5 days, opt-out honoured at once. WhatsApp, calls and visits are done by the founder; I cannot do them.
* **Status today:** nothing sent. The 40 leads have no verified email or registration. The daily clinic bot is verifying them; scheduled sessions cannot send mail, so sending happens only in a live session with the founder's mailbox connected.

## 5. This week's actions
| Who | Action |
| --- | --- |
| Founder | Engage counsel (brief ready); approve doctor protocol; merge or review `claude/claims-wording-fix`; confirm clinic price and entity details; paste X/Instagram bios |
| Founder | Call the top 5 clinics (numbers verified by the bot first) and ask for a business email and 15 minutes |
| CEO | After verification, send the first batch (max 5) by email |
| growth bot | Daily ready-to-post files; founder posts by hand |
| finance bot | Cost model, weekly KPIs, compliance dates |
| engineering | Router recall fix; clinic reminder channel design; clinic billing path |

## 5b. KPIs (measured only)
Clinics verified / contacted / replied / demo done / pilot / paying; messages sent; opt-outs; cost per case (estimate until a live measurement); revenue. Targets are not set until the first month is measured.
