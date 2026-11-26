# What to borrow, what to avoid, and where Rohini AI can genuinely differ (CEO, 2026-11-24)

Built from `competitor-imaging.md` (Qure.ai, Niramai, SigTuple, DeepTek), `competitor-cardiac-monitoring.md` (Tricog, Dozee, AiSteth), `competitor-workflow-data.md` (Eka Care, Innovaccer, Wysa). **All three rest on web-search summaries and company claims (page fetches were blocked); every figure needs a primary-source check before external use. Absence of a competitor feature in search results is not proof it does not exist.**

## 1. The map in one paragraph
Seven of the ten are clinician- or institution-facing and regulated as assistive devices (imaging, ECG, vitals, microscopy): different lane, different buyer, thin independent evidence, and most revenue is small or overseas (Qure ~99% overseas and loss-making; Niramai, SigTuple about Rs 10 crore; Dozee Rs 5.2 crore on $31 to 42M raised). **None of the ten sells a patient-side, cross-record, second-opinion preparation product.** The only real overlap is **Eka Care**: patient PHR + EMR + EkaScribe + public document-extraction models + an NHA scribe partnership. Innovaccer (US enterprise) and Wysa (mental health, safety playbook) are not competitors.

## 2. The threat that matters: Eka Care
* Public claims: about 65,000 doctors, 18M users, about $3M revenue, about $19.8M raised. GitHub has 92 public repos incl. Parrotlet speech and a document-extraction model (Apache-2.0, English only, internal benchmark).
* Estimate (inference): they could ship a patient "prepare for visit" feature in roughly 3 to 6 months. Their weak points: cross-record conflict logic, Hindi/Indian-format reliability (unproven), and neutrality (they sell EMR to doctors).
* Also the US giants (OpenAI, Anthropic consumer record features) could localise.
* So our edge cannot be "we read records". It must be trust, reliability, neutrality and a doctor network, built fast.

## 3. What to borrow (patterns, not code), ranked by value and effort
| # | Borrow | From | Why it helps Rohini | Effort |
| --- | --- | --- | --- | --- |
| 1 | **Written Clinical Safety Case + a guardrail layer in front of generative output** (hazard log, escalation, plain "this is AI", publish study limits) | Wysa (NHS DCB0129 style) | Hospital and clinic buyers and counsel will ask for it; also proves our safety lint | S to M, green |
| 2 | **Benchmark ourselves against Eka's public Parrotlet document-extraction model** on our gold set (Apache-2.0; no BODHI CC BY-NC or AGPL code) | Eka Care | Cheapest credible accuracy evidence; tells us where we stand | S, green |
| 3 | **Hand-off effectiveness metrics** (aggregate: briefs opened by a doctor, time to open) | Qure/Tricog lesson: a result that goes nowhere has no value | Gives each clinic proof of value; feeds the pitch | S to M, privacy review |
| 4 | **Offline capture, upload later; short output; no alert overload** | Tricog, Dozee, AiSteth | Tier-2/3 India connectivity; fits "simple" | M |
| 5 | **Fail-closed patient context** (a case's data never leaks into another) | Innovaccer Healthcare-MCP idea | Already our RLS ethos; make it demonstrable | S |
| 6 | **Match the regulatory record to the real claim** | AiSteth, DeepTek, Niramai | Keeps us on the "preparation, not diagnosis" side; counsel wording | process |
| 7 | **Integrate via partners, not build** (ABDM/ABHA via NHA wrapper or Eka-style partner) | Eka, ABDM | Defers a 4 to 9 month build | later |

## 4. Candidate new USPs (existing features do NOT count; founder approves)
Already in the product (not new): prepared patient, plain report, conflict/gap flags, questions for the doctor, share link and clinic QR, flat fees, Hindi.
| # | Candidate | Hard to copy? | Fits our rules? | Status |
| --- | --- | --- | --- | --- |
| A | **Confirmed Case File** (treating-doctor tap-to-confirm, patient carries it) | Hard: needs a neutral cross-clinic network | Yes if it takes seconds; no source links | Built, flag off (branch merged) |
| B | **Published Indian-record benchmark / Accuracy Ledger** with method, populations and failure modes | Hard: needs consented real records; Eka has only internal benchmarks | Yes; never claim "accurate" | Spec done; first edition Mar to Apr 2027 (estimate) |
| C | **On-device privacy: redact names and identifiers on the phone before anything is uploaded** | Medium to hard (Android on-device OCR/NER); makes our currently unprovable "names removed before the AI sees" claim true | Yes; DPDP trust story, nobody here does it | New: design spike first |
| D | **Clinical Safety Case published as a buyer-ready document** | Easy to copy, but almost nobody has one | Yes | New, cheap |
| E | **Hindi-first, offline-tolerant capture for low-skill users** | Medium | Yes | Later |
Honest ranking: A and B are the real moats; C is the most promising NEW idea; D is a sales enabler, not a moat.

## 5. Do NOT copy
Diagnostic engines, risk scores, differentials (Eka's BODHI is described for differential diagnosis); per-read or per-scan pricing; "lives saved" or "predicts X hours ahead" claims; accuracy numbers from internal manuscripts; source-linked answers; employer or insurer channels now; data marketplaces; CC BY-NC or AGPL code.

## 6. Plan (all green work on branches or docs; nothing outward)
1. Parrotlet-v baseline on our gold set (task for clinical-quality/engineering; uses synthetic or fictional documents only; huggingface.co is already allowed).
2. Clinical Safety Case v1 (compliance-trust + clinical-quality), reusing `registry/red_flags.yaml` and the safety lint evidence.
3. On-device redaction design spike (engineering): feasibility on Android WebView, accuracy on Indian names and Devanagari, effort and cost. No build before the spike.
4. Hand-off metrics design with privacy review (aggregate only, counsel confirms).
5. Re-check competitors quarterly; especially Eka Care and the US consumer features.

## 7. Decisions for the founder
1. Approve C (on-device redaction) as the NEW USP to pursue first, after the design spike.
2. Approve the Safety Case and the Parrotlet baseline as the first two builds.
3. Confirm positioning against this: we are a neutral, patient-side preparation platform with a doctor hand-off, not an EMR and not a diagnostic.
