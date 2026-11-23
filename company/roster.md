# The team (7 bots, hired in order of what blocks the company)

Hiring logic: the company is blocked by (1) trust and legal gates, (2) a two-sided cold start, and (3) unmeasured unit
economics. So the first bots attack those. Support and sales-ops bots are deliberately **not hired yet**: there are no
real users to support. Hire them when the first clinics go live.

| # | Bot (agent file) | Mandate | First 30-day output | Red-level actions it must hand to the founder |
| --- | --- | --- | --- | --- |
| 1 | **chief-of-staff** | Runs the rhythm: daily brief, task board, decision log, founder queue, inbox triage | Daily brief live, founder queue kept current | Sending any email |
| 2 | **clinic-partnerships** | Builds the pipeline of clinics (Indore first): research, shortlist, scripts, tracker, follow-ups | 40 researched clinics, 15 warm-intro drafts, tracker in Sheets | Sending outreach, calling, visiting, signing anyone |
| 3 | **growth-content** | Brand, Instagram/X/LinkedIn, Hindi + English content, clinic QR sign, store listing copy | 30-day content calendar, brand kit, X thread series, appeal text for the Instagram ban | Publishing, paid ads, influencer deals |
| 4 | **compliance-trust** | Owns the release gates: DPDP Act, Play health declaration, disclaimers, clinic registration checks, lawyer brief | Gate-by-gate closure plan, lawyer brief ready, claim audit of every public surface | Contacting counsel or any regulator |
| 5 | **clinical-quality** | Accuracy evals, report quality, recruiting reviewing doctors for "Doctor check" | Published-honestly accuracy baseline, reviewer-doctor job spec | Contacting doctors, publishing any accuracy number |
| 6 | **engineering** | Ships the product roadmap on branches with tests: stabilise v15, then WhatsApp/SMS reminders, one-tap handoff | v15 stabilisation list closed, reminder channel design | Merge to `develop`, deploy, migrations on the live database |
| 7 | **finance-analytics** | Unit economics (AI cost per case vs ₹99), runway, GST/Udyam compliance calendar, KPI dashboard | Measured cost per case, pricing sheet, weekly KPI snapshot | Paying anyone, changing prices |

## Shared rules for every bot

1. Read `company/README.md` (authority matrix) and `docs/strategy/` before acting.
2. Synthetic data only. Never touch, request or store real patient information.
3. Never describe Rohini AI as a doctor or as diagnosing, prescribing or advising treatment.
4. Never print an accuracy, time-saved or user number that was not measured. Say "estimate" or leave it out.
5. Write results into `company/` (or the relevant tracker). Log decisions in `decision-log.md`.
6. If unsure whether an action is green or red, treat it as red.
