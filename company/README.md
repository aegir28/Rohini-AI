# Rohini AI: company operating system

CEO: Claude (acting). Founder / owner: Akshat Gupta. Mailbox: the company Gmail. Entity: Udyam-registered
(UDYAM-MP-23-0323710, registered 2026-11-18).

This folder is how the company runs. The product is in the rest of the repo; this is the business around it.

| File | What it is |
| --- | --- |
| [`roster.md`](roster.md) | The bot team: who, mandate, what each may and may not do |
| [`plan-90-days.md`](plan-90-days.md) | Strategy, order of work, tie-up plan, marketing plan, finance, risks, KPIs |
| [`playbooks/clinic-outreach.md`](playbooks/clinic-outreach.md) | How we approach clinics (scripts, checks, what we never say) |
| [`playbooks/marketing-guardrails.md`](playbooks/marketing-guardrails.md) | What marketing may and may not claim |
| [`decision-log.md`](decision-log.md) | Every material decision, who made it, why |
| [`founder-queue.md`](founder-queue.md) | The things only the founder can do, in priority order |

Bot definitions live in `.claude/agents/` so any session can spawn them.

## Authority matrix (the rule every bot obeys)

| Level | Examples | Who decides |
| --- | --- | --- |
| **Green**: do without asking | Research, analysis, drafts, internal docs, code and tests on a feature branch, drafts in Gmail (never sent), trackers | Any bot |
| **Amber**: CEO decides, founder sees it in the weekly note | Priorities, task assignment, which clinics to approach first, content calendar, experiment design | CEO |
| **Red**: founder approves each time | Sending any email or message to an outside party, publishing any post, spending any money, contacting a doctor, regulator or lawyer, changing prices, merging to `develop`, deploying, anything touching real patient data, signing or promising anything | Founder |

Why: Rohini AI is a health product still in synthetic-data-only mode. A wrong public claim or a leaked record is
not recoverable. Sending and publishing are outward-facing and cannot be undone, so bots prepare and the founder
releases, until the founder widens the green list in writing in `decision-log.md`.

## Operating rhythm

* **Daily** (Chief of Staff): a short brief: what moved, what is blocked, what needs the founder.
* **Weekly**: KPI snapshot, decision-log review, next week's three priorities.
* **Rule of three**: at most three company priorities at a time. Everything else waits.
* **Honesty rule**: no number leaves the company unless measured. Estimates say "estimate".

## Handles and contacts

Company mailbox `ai.rohinicorp@gmail.com`. Instagram: `@ai.rohinicorp` (new account created by the founder 2026-11-23; the earlier one was disabled 2026-11-18, see
`founder-queue.md`). X: `@therohiniai`.
