# Finance and unit economics (ESTIMATES, prepared 2026-11-23 by finance-analytics)

**Read this first.** Nothing below is a live measurement. No model or provider API call was made and no money was
spent (no key exists). Token counts come from the repo's **scripted offline** evaluation; output tokens, reasoning,
images, chat, caching, conversion, volumes and fees are **assumptions** shown with their inputs. Prices come from web
search on 2026-11-23; the provider pages themselves (developers.openai.com, ai.google.dev, support.google.com) could
**not** be opened from this environment, so the model prices are **not verified from an official page**. Change any
input in `finance/cost-model.xlsx` (or `cost-model.csv`, same cells as formulas) and everything recomputes.

Files: `finance/cost-model.xlsx` (live formulas, Low/Base/High columns B/C/D), `finance/cost-model.csv` (same grid as plain
text formulas), `finance/kpi-weekly.md`, `finance/measurement-plan.md`, `finance/compliance-calendar.md`,
`finance/evidence/scripted-call-pattern-by-purpose.json`.

## 1. Headline

| | Low | Base | High |
| --- | ---: | ---: | ---: |
| **ESTIMATED AI cost per full case, gpt-6-luna** (51 specialists + reconciliation + extraction + vision + chat), list price | USD 0.032 = INR 3.0 | USD 0.065 = INR 6.2 | USD 0.171 = INR 16.2 |
| **ESTIMATED, gemini-3.1-flash-lite** | USD 0.086 = INR 8.1 | USD 0.181 = INR 17.2 | USD 0.484 = INR 46.0 |
| Net received for one Single report (Rs 99) via Play, after GST, Play fee 10 / 15 / 30 % (+GST on fee) and refund allowance | INR 73.2 | INR 67.4 | INR 50.0 |

* **Does Rs 99 cover it? Yes, on the two models the repo is configured for, in every Low/Base/High case** (worst margin on a
  Single: about INR 33 with Luna, about INR 2 with Gemini in the High case with a 30 % Play fee). The Gemini High case is
  nearly zero margin, so it is not comfortable.
* **No, if a stronger model is used for all 51 specialists.** At HYPOTHETICAL list prices of USD 5 in / 20 out (the registry's
  `fake-large` test price, not a real model) the full plan costs INR 141 / 274 / 703 and loses money on Rs 99 in all three
  cases. At USD 1 / 4 (`fake-medium`) it costs INR 28 / 55 / 141 and fails only in the High case.
* **Output tokens (including reasoning) decide the result, not input.** Input is the measured part (about 203k to 569k per case
  incl. extras); output is unmeasured and assumed.
* Margin figures exclude fixed costs, doctor-reviewer fees, legal, CA and marketing.

## 2. How the cost was built

### 2.1 Measured call pattern (offline, scripted provider)
`evals/run_eval.py` with `SEVOAI_SPECIALIST_PLAN=all_enabled SPECIALIST_SIGNAL_GATE=false` over the 24 synthetic cases, run
here with no network: **59.1 model calls and 227,762 tokens per case** (213,126 input mean, range 193,282 to 239,342; output
14,636). This matches PROGRESS.md (about 223k tokens, gate 235,000) and `evals/gates.yaml` (64 calls). Split by purpose (mean
per case): 51 specialists about 3.9k input each (about 199k total), `review.interim` 4 calls about 5.3k, interim assessment
about 4.7k, interim comparison about 3.0k, fact extraction 2 calls about 1.4k. The default deployed plan is **routed**
(`SEVOAI_SPECIALIST_PLAN=routed`, 8 to 11 scripted calls, about 27k input per case); the live run 274edabf made 5 specialist calls.

Limits of that measurement:
* Input tokens use a stand-in tokenizer (characters / 4), not a provider tokenizer.
* Scripted **output** is about 268 tokens per specialist, far below a real structured answer plus reasoning. Real output is **unmeasured**.
* Stages not in the 59-call scripted pattern (personalised questions, final report, Hindi translation, vision reading of
  images, case chat) add calls live. They are modelled as assumptions.
* Older doc `docs/canary-51-specialists.md` estimated about USD 0.12 per case at 1.9k input per specialist; measured input is now about
  3.9k per specialist, so that table is out of date.

### 2.2 Scenario inputs (all in `cost-model.xlsx` rows 11 to 29)
| Driver | Low | Base | High | Status |
| --- | ---: | ---: | ---: | --- |
| Pipeline input tokens | 193,282 | 213,126 | 300,000 | Low/Base measured (scripted, chars/4); High assumed (long record) |
| Output tokens per specialist call (incl. reasoning) | 300 | 900 | 2,500 | ASSUMPTION |
| Output tokens, all other stages | 8,000 | 20,000 | 60,000 | ASSUMPTION |
| Extra input for questions, final report, translation | 10,000 | 20,000 | 40,000 | ASSUMPTION |
| Images read per case (1,500 in / 600 out each) | 0 | 3 | 8 | ASSUMPTION (document pages and photos driver) |
| Chat messages per case (8,000 in / 500 out each; limit is 20) | 0 | 5 | 20 | ASSUMPTION |
| Specialist calls re-asked once | 0 % | 5 % | 20 % | ASSUMPTION |
| **Total input tokens per case, full plan** | 203,282 | 287,563 | 569,124 | formula |
| **Total output tokens per case, full plan** | 23,300 | 72,495 | 227,800 | formula |
| Routed plan input / output | 38,413 / 9,200 | 99,341 / 29,025 | 259,984 / 89,800 | formula (4 or 5 specialists) |

What drives cost up: more document pages or photos (input, images), chat (20 messages is about 160k input at 8k each, the
largest High driver), re-asks, reasoning effort (output), and plan (all 51 versus routed). A **re-analysis** costs a
report (docs/credits.md), reuses stored readings and facts, so it is a second paid case, not a free add-on.

### 2.3 Prices used (USD per 1M tokens) and verification
| Model (registry tier) | In | Out | Cached in | Status |
| --- | ---: | ---: | ---: | --- |
| gpt-6-luna (openai, tiers 1 to 3 all map to it) | 0.10 | 0.50 | 0.01 (write 0.125) | `registry/models.yaml`, owner-supplied 2026-10-10; search 2026-11-23 repeats 0.10 / 0.50 / 0.01 on aggregators (pricepertoken.com, getmaxim.ai, apidog.com). **Official page not read: UNVERIFIED.** Above 272,000 input tokens per request the rate doubles; a request here is about 4k to 8k, so not reached. |
| gemini-3.1-flash-lite (gemini, tiers 1 to 3) | 0.25 | 1.50 | 0.025 | In/out confirmed in Google's launch blog (blog.google, via search 2026-11-23); cache from aggregators only. Free tier is not a production price. Vertex page showed a 2026-07-09 discontinuation date for the entry: check the model is still sold. |
| fake-small / fake-medium / fake-large | 0.10 / 1 / 5 | 0.40 / 4 / 20 | n/a | Test fixtures, **not real prices**; used only as hypothetical points to show where Rs 99 breaks. |
| Anthropic and other providers | blank | blank | | Not in the registry; not priced. |

Both configured provider records are `synthetic_test_only`; no zero-data-retention approval exists, so none of this can run on
real patient data. `render.yaml` selects OpenAI (Luna) while `docs/provider-integration.md` says Gemini is the default: the founder
should confirm which is live (founder-queue item 13).

### 2.4 Results, USD and INR per case (list price, no cache; INR at 95 per USD)
| Plan and model | Low | Base | High |
| --- | ---: | ---: | ---: |
| Full 51, gpt-6-luna | 0.032 / 3.0 | 0.065 / 6.2 | 0.171 / 16.2 |
| Full 51, gemini-3.1-flash-lite | 0.086 / 8.1 | 0.181 / 17.2 | 0.484 / 46.0 |
| Full 51, hypothetical USD 1/4 | 0.296 / 28.2 | 0.578 / 54.9 | 1.48 / 140.6 |
| Full 51, hypothetical USD 5/20 | 1.48 / 140.8 | 2.89 / 274.3 | 7.40 / 703.2 |
| Routed, gpt-6-luna | 0.008 / 0.8 | 0.024 / 2.3 | 0.071 / 6.7 |
| Routed, gemini-3.1-flash-lite | 0.023 / 2.2 | 0.068 / 6.5 | 0.200 / 19.0 |
| Routed, hypothetical USD 1/4 | 0.075 / 7.1 | 0.215 / 20.5 | 0.619 / 58.8 |
| Routed, hypothetical USD 5/20 | 0.376 / 35.7 | 1.08 / 102.3 | 3.10 / 294.1 |

Routing (max 3 + Medication Safety) cuts cost by about 60 % to 75 % on the same prices because the 51 specialist calls dominate
input. It changes what the report covers; the "every perspective reviews every case" decision is a product call, and a
frontier model on the routed plan at USD 5/20 would still exceed Rs 99 in the Base and High cases.

### 2.5 Cache and batch scenarios
* **Prompt cache (assumes 60 % of specialist input is the shared prefix and 90 % of it hits):** Luna INR 2.2 / 5.3 / 14.9 (saves about
  8 % to 26 %), Gemini INR 6.1 / 14.9 / 42.7 (saves about 7 % to 25 %). The saving is small because output tokens dominate.
  **Caveat:** the 51 specialists are sent in one parallel wave, so no call can read a cache another call is still writing. A hit
  needs one warm-up call first, then the other 50. The hit rate (`cached_in=` in the log) is unmeasured.
* **Batch (50 %, Luna 0.05/0.25, Gemini 0.125/0.75, aggregator prices, UNVERIFIED):** Luna USD 0.016 / 0.033 / 0.085,
  Gemini USD 0.043 / 0.090 / 0.242. Batch is asynchronous (up to 24 h) and the product promises a report in minutes
  (hard deadline 300 s), so it fits **evaluation runs only**, not live cases.

## 3. Revenue per report

Prices are GST-inclusive (docs/credits.md, "Prices include GST"); GST 18 % is the figure used by secondary sources for digital
services: **accountant to confirm** rate, inclusive treatment and who remits.

| Pack | Price (GST incl.) | Per report | Net of GST per report | Net received per report via Play: best / base / worst (fee 10 / 15 / 30 %) | via Razorpay web (2.36 % / 3.54 %) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Single (`pack_1`) | Rs 99 | 99.0 | 83.90 | 73.2 / 67.4 / 50.0 | 80.7 / 79.9 / 76.2 |
| Family (`pack_3`) | Rs 499 | 166.3 | 140.96 | 122.9 / 113.2 / 84.0 | 135.6 / 134.2 / 128.0 |
| Care (`pack_10`) | Rs 1,399 | 139.9 | 118.56 | 103.4 / 95.2 / 70.7 | 114.1 / 112.9 / 107.7 |
| Blended (50 / 30 / 20 % of reports, ASSUMED) | | 127.4 | | 94.1 / 86.7 / 64.3 | |

Deductions: Play service fee on the tax-exclusive price plus 18 % GST on that fee (input credit not assumed); cash-refund
allowance 1 / 2 / 5 % (ASSUMPTION). Failed analyses return the report (`credits_refund_run`), so they cost AI spend, not
cash: modelled as failure rate 1 / 3 / 8 % x half a run's cost. Packs are one-time purchases; unused reports (breakage) are ignored.

Fee status:
* **Google Play (UNVERIFIED for India).** Search summaries conflict: 15 % standard on the first USD 1M a year (older rule), 10 %
  first-USD-1M and 15 % new-install / 20 % existing-install in the March 2026 overhaul, 30 % old standard; Google says the new
  structure reaches the rest of the world by 2027-09-30; no India-specific figure and no health-category rule found. The app is
  Play-Billing only (no payment link in the app). Check the Play Console fee page.
* **Razorpay:** 2 % + 18 % GST (about 2.36 %) domestic including UPI; 3 % + GST for premium methods; Razorpay blog posts
  (search 2026-11-23), pricing page not read; one post mentions a time-limited fee waiver (unconfirmed). Web channel is not in the app today.
* **GST on Play sales:** Google's tax documentation (via search) says it collects and remits GST on Play Billing sales and
  deducts it from proceeds. CA to confirm.

**Break-even AI cost per report** (where margin before fixed costs is zero): Single INR 50 to 73 (USD 0.53 to 0.77), Family
INR 84 to 123, Care INR 71 to 103, blended INR 64 to 94.

### Unit margin per paid report (net received minus AI cost x failure load)
| | Low | Base | High |
| --- | ---: | ---: | ---: |
| Luna full, Single | 70.1 | 61.1 | 33.1 |
| Luna full, blended | 91.1 | 80.4 | 47.5 |
| Luna routed, Single | 72.4 | 65.0 | 43.0 |
| Gemini full, Single | 65.0 | 50.0 | **2.2** |
| Gemini full, blended | 85.9 | 69.3 | 16.5 |
| Gemini routed, Single | 70.9 | 60.8 | 30.3 |
| Hypothetical USD 1/4 full, Single | 44.9 | 11.7 | **-96.3 (NOT COVERED)** |
| Hypothetical USD 5/20 full, Single | **-68.4** | **-211.1** | **-681.3 (NOT COVERED)** |

**Free reports:** every signup gets one free report, a full run with no revenue: INR 3 to 16 (Luna) or 8 to 48 (Gemini) per
signup. At an ASSUMED 5 / 10 / 20 % signup-to-paid conversion the free-report cost carried per paying customer is about INR
164 / 174 / 239 on Gemini (Low/Base/High columns mix cost and conversion cases), which is larger than the AI cost of the paid
report itself. Conversion is not measured.

**Risk note:** the gateway's per-run cap is `ADVISORAI_AI_RUN_BUDGET_USD=1.00` (about INR 95), which is more than the whole
net Single price. It is a runaway stop, not a cost target (changing it is a founder decision).

## 4. Other costs (monthly, ESTIMATES; USD at 95 INR)

| Item | Low | Base | High | Source / status |
| --- | ---: | ---: | ---: | --- |
| Render web service | USD 7 Starter | USD 25 Standard | USD 25 | render.com/pricing via search; performance doc says Starter minimum, Standard comfortable; repo is on Free now (cannot hold 26 to 51 parallel calls reliably) |
| Render workspace plan | 0 | 0 | USD 25 Pro | third-party only, unverified |
| Supabase Pro (needed for real data) | USD 25 | USD 25 | USD 35 | supabase.com/pricing via search (Pro 25, 10 compute credit); High adds an assumed 10 |
| n8n Cloud | 0 | 0 | EUR 24 | not needed with `ORCHESTRATOR=local`; Starter about EUR 20 annual / 24 monthly, third-party, unverified |
| Netlify | 0 | 0 | USD 20 | no Netlify deployment found in repo (no hosted website); Free 0, Personal 9, Pro 20 |
| Firebase Cloud Messaging (push) | 0 | 0 | 0 | firebase.google.com: no-cost product |
| Domain | INR 50 | INR 100 | INR 125 | placeholder, UNVERIFIED |
| Other tools | blank | blank | blank | founder to fill |
| **Fixed total** | **INR 3,090** | **INR 4,850** | **INR 12,722** | formula; excludes doctor reviewers, lawyer, CA, marketing, one-offs |

One-offs: SMS DLT registration about INR 5,900 incl. GST (vendor blogs, unverified); Google Play developer registration
USD 25 one-time (verify if already paid); legal and CA fees: blank.

### Reminder channel (NOT BUILT: a budget, not a cost)
| Per message incl. 18 % GST | Low | Base | High | Status |
| --- | ---: | ---: | ---: | --- |
| WhatsApp utility (Meta about INR 0.115 + BSP markup 0.10 / 0.20 / 0.30) | 0.25 | 0.37 | 0.49 | Vendor blogs; Meta rate card not read; marketing template about INR 0.8631; sources disagree on the 2026-10-01 service-message change |
| Transactional SMS (DLT) INR 0.10 / 0.20 / 0.30 before GST | 0.12 | 0.24 | 0.35 | Vendor blogs, range only |
| WhatsApp per clinic per month at 300 / 600 / 1,500 reminders (ASSUMED) | 76 | 223 | 735 | formula |

A clinic at INR 1,999 a month (net of GST about INR 1,694) therefore carries roughly INR 35 to 735 of reminder cost on these
assumptions; it is not a margin risk unless message volume is far higher.

## 5. Break-even and runway (volumes are ASSUMPTIONS, not forecasts)

Basis: Base fee case, Gemini (and Luna for comparison) full plan at Base tokens, 30 % extra free reports, INR 1,999 clinic
plan (PLACEHOLDER, owner to confirm; GST-inclusive assumed; 30-day trial months ignored), Base fixed cost INR 4,850.

| | A: 100 reports, 0 clinics | B: 500 reports, 10 clinics | C: 2,000 reports, 30 clinics |
| --- | ---: | ---: | ---: |
| Net received from patients per month | 8,668 | 43,342 | 173,366 |
| Net clinic revenue per month | 0 | 16,469 | 49,407 |
| AI cost, Gemini full (paid + free + failures) | 2,264 | 11,321 | 45,286 |
| AI cost, Luna full | 815 | 4,074 | 16,297 |
| Reminders (WhatsApp, base) | 0 | 2,230 | 6,691 |
| Fixed | 4,850 | 4,850 | 4,850 |
| **Monthly contribution, Gemini** | **1,554** | **41,409** | **165,947** |
| **Monthly contribution, Luna** | **3,003** | **48,656** | **194,936** |

Break-even with no clinics: about **76 paid reports a month on Gemini, about 62 on Luna** (Base). Runway in months needs the cash
balance, which is **blank**: enter it in the `Cash in bank` row. Missing from every scenario: doctor-reviewer fees (undecided),
legal, CA, marketing, support time, GST/TDS compliance cost, any AI price rise, and the fact that real volume at launch is zero
until the trust gates close (`company/plan-90-days.md`). Until the gates close **revenue is zero**, so the real near-term runway is
fixed cost plus the synthetic test spend only.

## 6. What would make unit economics work

1. **Keep the cheap model for the 51 specialists and spend where it matters.** The big-model cost is multiplied by 51. If a
   stronger model is needed for safety (Interim Doctor B, final report, medication safety), use it only on those 3 to 5 calls
   (tier 2/3 per task already supported by `registry/models.yaml` tasks) and keep the fan-out on the cheap tier. Mixed-tier
   cost is not modelled yet: run it in the model once prices are real.
2. **Routing:** routed plan is the deployed default and costs roughly a third to a quarter of the full plan. "All 51 review
   every case" is a product decision (docs/ai-architecture.md); price it against Rs 99 before making it the default.
3. **Cap output and reasoning.** Output dominates. Specialist reasoning is documented as `low` (docs/performance.md) while
   `render.yaml` states `medium` minimum: reconcile, then measure the cost difference (measurement plan).
4. **Caching:** worth building a warm-up call before the fan-out, but expect only about 7 to 26 % saving; measure `cached_in`.
5. **Limit chat and re-analysis exposure.** 20 chat messages at 8k context each is the largest High driver; trim context per
   turn or lower the 20-message limit. A re-analysis costs a credit already.
6. **Free report:** consider a routed-plan free report (or fewer specialists) because it carries no revenue.
7. **Price tests (founder decision; nothing changed here):** Rs 99 covers Luna/Gemini even at 30 % Play fee. The Family card
   (INR 166 per report) and Care (INR 140) leave more room. A price test is only needed if a pricier model is chosen or the
   measured High case materialises. Never change prices without the founder.
8. **Reduce the Play fee:** check enrolment in the reduced-fee programme in Play Console.
9. **Budget guard:** consider a per-run cap near the measured p95 once known.

## 7. Measure live, once a key and approvals exist
See `finance/measurement-plan.md`: about 40 synthetic runs, log fields per call, queries from `docs/observability.md`, never
real data, founder approval before any spend. Before that, the repo's own statement stands: live cost per case is **not measured**.

## 8. Not verified, and questions for the founder
Not verified: official Luna and Gemini price pages (blocked hosts); Luna cache/batch prices; Google Play fee for India and
category; Razorpay current rate card; WhatsApp and SMS India rates; Supabase, Render, n8n, Netlify plan details (third-party
pages); domain price; GST registration status and treatment; TDS section mapping under the new Act; all volumes and conversion.

Questions: (1) Which provider is live, Luna or Gemini? (2) Is the clinic plan INR 1,999 inclusive of GST? (3) Is the entity a sole
proprietorship, and is it GST-registered or does it have a TAN? (4) What cash balance and monthly budget should the runway use?
(5) May finance-analytics run the approved ~40-case synthetic measurement once a key exists, and with what ceiling in INR?
(6) Is "all 51 on every case" a fixed product promise or can the default stay routed? (7) Doctor-reviewer fee per review, to price
Doctor check? (8) Which Play fee tier is shown in your Play Console?

## 9. Source list (search dates 2026-11-23; none were official pages read in full)
* OpenAI GPT-6 Luna: developers.openai.com/docs/models/gpt-6-luna (listed, not readable here); pricepertoken.com, getmaxim.ai, apidog.com
* Gemini 3.1 Flash-Lite: blog.google (Gemini 3.1 Flash-Lite announcement); openrouter.ai batch listing; cloudprice.net
* Google Play fees: android-developers.googleblog.com (2026/03 "a new era for choice and openness"); blog.google India posts; etvbharat.com; support.google.com/googleplay/android-developer/answer/112622 and /16954621 (not readable here)
* Razorpay: razorpay.com/blog/razorpay-payment-gateway-pricing-explained; razorpay.com/pricing
* Render: render.com/pricing; Supabase: supabase.com/pricing, supabase.com/docs/guides/platform/billing-faq; n8n: n8n.io/pricing, zapier and hackceleration summaries; Netlify: netlify.com/pricing; Firebase: firebase.google.com/pricing
* WhatsApp: developers.facebook.com/documentation/business-messaging/whatsapp/pricing; myoperator.com and montymobile.com India blogs; SMS: messagecentral.com, smsgatewayhub.com
* Tax: tallysolutions.com, razorpay.com/learn/gst-registration-limits, india-briefing.com (OIDAR), cleartax.in (194J), caclubindia.com, eztax.in calendar, incometaxindia.gov.in
* FX: hdfcsky.com rupee reports (93.27 on 2026-11-18); the model uses the repo default 95
