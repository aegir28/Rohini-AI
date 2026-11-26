# Rohini AI: Clinical Safety Case and Hazard Log

Version 0.1 DRAFT, 2026-11-26. Prepared by the compliance-trust bot from the repository on branch `claude/relaxed-gauss-mb0xu4`.
Status: **internal draft for founder review; not sent to anyone; not signed by anyone.** Synthetic data only.

**How to read this.** The structure (scope, hazard log, controls, incident process, clinical oversight, limits, sign-off) follows the
general shape of a clinical safety case and hazard log of the kind used in the NHS (DCB0129 style). **Rohini AI does not claim
compliance with DCB0129 or any other standard.** DCB0129 is an English standard; it is used here only as a model for a sensible
structure. No Clinical Safety Officer has been appointed and nothing here has been reviewed by a clinician or a lawyer.

**Honesty rules used in this document.**
* A control is listed only if it was found in the code or a document in the repository. File paths are given so a reviewer can check.
* A control that is described in a document but not shown to run is marked "(not proven)".
* Gaps are written as **open actions** (OA-nn). Nothing is described as validated, safe or accurate.
* No accuracy, savings, or user number is stated as a result. Where the repository holds a score from the synthetic test set, it is
  described only as a regression floor on invented cases, not as a measure of real-world performance.

---

## 1. Scope and intended use

### 1.1 What Rohini AI is, in plain words

Rohini AI is an AI **second-opinion preparation** tool for patients and their families. A person adds their own medical records
(photos and PDFs of lab reports, prescriptions, scans, discharge papers). The software reads them and produces:

1. a plain-language report: what the records say, lab values next to the ranges printed on the report, medicines in everyday words,
   and what looks missing, unclear or in conflict between records;
2. a short list of **questions to take to a qualified doctor**;
3. a list of warning signs that need urgent help, matched to the kind of case;
4. optionally, a view for a doctor: the patient can send the finished report to a doctor or clinic through a share link, so the doctor
   sees a short structured brief before the visit.

Reports are in English and Hindi/Hinglish. A family account can hold several people (for example a parent or a child).

**The one-line purpose:** before a person sees a doctor for a second opinion, they know what is in their records and what to ask.

### 1.2 Intended users

Adults who have their own records or who look after a family member's records, and doctors or clinics who receive a report that the
patient chose to send. The app is rated for adults (18+); a parent or guardian may add a child's records (see hazard H10).

### 1.3 What it is NOT

| It is not | What that means in practice |
| --- | --- |
| A doctor | It has no medical licence, does not examine anyone, and never describes itself as a doctor. |
| A diagnosis tool | It does not tell a person what disease they have. The report may show what a document already states, and "what doctors usually consider" as items to ask about. |
| A prescriber or treatment adviser | It never tells anyone to start, stop, skip or change a medicine or dose. Dose ranges in the reference data are used for checking a printed dose, never to recommend one. |
| A verdict on a doctor | It never says a doctor is wrong, ranks doctors, or picks a winner between two opinions. |
| An emergency service | It shows "call 112 or 108" text and warning signs; it does not monitor anyone or call anyone. |
| A medical device approved by any regulator | Whether it falls under medical-device software rules is an open question for counsel (`company/legal/lawyer-brief.md`, questions 10 to 12). |
| Validated | No clinician has reviewed any output or reference item. See section 6. |

The doctor always decides. This wording is the product's own rule (`company/playbooks/positioning.md`) and is repeated in the app
(`frontend/src/i18n/en.ts`: `disclaimer.short`).

### 1.4 Current operating state (what is actually live)

* **Synthetic data only.** The server refuses to start in real-data mode unless every gate in `registry/release_gates.yaml` is
  `PASS_WITH_EVIDENCE` and the owner approves; the database has an `is_synthetic` check. Nothing inspects the content of an upload,
  so this is a control on people, not a technical block (`docs/security.md`, `company/launch/qa-report.md` P0-1).
* **Release gates.** As last reviewed 2026-10-10, `owner_approval.approved` is `false`; `clinical_validation`,
  `registered_clinician_oversight` and `modality_validation` are `NOT_TESTED`; `legal_regulatory_review` is `EXTERNAL_REVIEW_REQUIRED`
  (`registry/release_gates.yaml`).
* **Outputs so far** have come from scripted stand-ins for the AI model and from synthetic records. A live-model run on the gold
  documents has not been made (`docs/accuracy.md`, "What to fix next").
* **Not live:** the Confirmed Case File (doctor taps Confirmed / Corrected on facts) is built behind a flag that is off by default
  and its migration has not been applied (`company/engineering/confirmed-case-file.md`).

---

## 2. Hazard log

Method: for each hazard, the cause, the harm that could follow, the controls that exist today (code or process), a residual risk
rating, an owner, and open actions. Ratings are **qualitative judgements by the drafting bot, not measured probabilities**. Scale:
Low / Medium / High, assessed assuming the controls work as described and **before any clinical review**. Because nothing has been
clinically reviewed and no live-model run exists, no residual risk is rated "Low" with confidence; ratings must be re-assessed by
the clinical lead.

Owners are roles (no person has been appointed to "clinical lead" or "clinical safety officer"): **Founder**, **Engineering bot**,
**Clinical lead (unappointed)**, **Counsel (not yet engaged)**, **Compliance-trust bot**.

### H1. Wrong dose or medicine misread

* **Cause.** Poor photo, handwriting, look-alike brand names, shorthand (OD, BD, TDS, HS, "x 5/7"), a model that skips or misreads a
  medicine, or an OCR error.
* **Possible harm.** The patient (or their doctor, from the brief) works from a wrong medicine or dose; a question to the doctor is
  built on a false premise; a real interaction or duplicate is missed.
* **Existing controls.**
  * Two readings of the same field that disagree become `unreadable`, are never shown as a fact, and are counted and mentioned once
    (`docs/mistake-learning.md`, Round 8; `backend/app/casemodel/crosscheck.py`, `labparse.py`).
  * A shown dose or medicine must appear in the person's records or the sentence is dropped: `item_violations` in
    `backend/app/casemodel/guard.py` raises `unknown_medicine` and `dose_not_in_records`.
  * A medicine's purpose is overwritten from the reference list, not from the model (`registry/medicines.yaml`, `grounding.py`); a
    medicine not in the list says "ask your doctor or pharmacist" (`docs/clinical-review.md`).
  * Every extracted fact needs an exact quote verified against its page (`docs/ai-architecture.md`, fact extraction).
  * The Confirmed Case File would let a doctor correct a medicine as printed (flag off; see H13).
  * Regression cases for dose/duration mistakes (`evals/regressions/`, lessons L036 and others in `registry/lessons.yaml`).
* **Residual risk.** **High until a live-model run exists.** The controls have been exercised against synthetic text and scripted
  extractions only (`docs/accuracy.md`). They check that a shown dose matches the extracted text; they cannot detect a dose that was
  read wrongly from the image and then consistently carried through.
* **Owner.** Engineering bot (controls); Clinical lead (review of the medicine list).
* **Open actions.** OA-01 live-model run on image versions of the gold documents. OA-02 clinician review of `registry/medicines.yaml`
  (311 items, all `draft`). OA-03 a visible "check this against your paper prescription" line next to every medicine dose (confirm
  whether it exists; not found in this review).

### H2. Missed urgent warning sign

* **Cause.** The person describes an emergency in words the rules do not match (other wording, other language, spelling), or the
  warning-sign text for the case type is incomplete, or the person never types the symptom and it sits only in a document.
* **Possible harm.** A person with a time-critical condition is not told to seek urgent help and continues to read a report.
* **Existing controls.**
  * Deterministic red-flag screen with no AI, rules only, nothing stored or logged: `backend/app/safety/red_flags.py`, exposed at
    `POST` safety check in `backend/app/api/cases.py`. The new-case screen calls it before the case is created and, if it fires,
    shows the urgent message and stops (`frontend/src/app/(app)/cases/new/page.tsx`, around line 72).
  * The case chat has its own urgent screen in English, Hindi and Hinglish (self-harm, cardiac, breathing, fainting, bleeding, stroke,
    seizure, allergy); the urgent message is shown first and self-harm wins over other categories (`backend/app/chat/safety.py`
    `urgent_category`).
  * In the report, the emergency banner follows recorded symptoms: `enforce` in `backend/app/casemodel/guard.py` forces the banner
    (with "112") when a symptom matches `RED_FLAG`.
  * Warning signs per case type are code-selected, so a fever case never shows chest-pain advice and the reverse
    (`registry/red_flags.yaml`, `registry/case_types.yaml`, `backend/app/casemodel/registries.py`).
  * The app shows "In an emergency call 112 or 108" on the landing and on the urgent screens (`frontend/src/i18n/en.ts`: `land.top`,
    `urgent.action`, `sr.urgent`).
* **Residual risk.** **High.** Findings from this review:
  * The new-case screen's rules (`safety/red_flags.py`) are English-only and short; Hindi and Hinglish are covered in the chat screen
    but not in the new-case screen's rule set.
  * The check runs from the client before case creation; the server does not refuse to create a case when it was skipped.
  * In `registry/case_types.yaml`, `mental_health` uses the `default` warning signs, which list breathing, chest pain, fainting and
    seizure but **not self-harm**. Self-harm is covered by the chat screen and by the `RED_FLAG` banner rule, but not by the
    case-type warning-sign list.
  * All warning-sign lists are `draft` and unreviewed by a clinician.
  * Rules match phrases; they will miss many real descriptions. They are a floor, not a clinical triage.
* **Owner.** Engineering bot (code); Clinical lead (content).
* **Open actions.** OA-04 clinician review of `registry/red_flags.yaml` and the rule phrases, with Hindi/Hinglish reviewed by a
  native-speaker clinician. OA-05 add Hindi/Hinglish phrases to the new-case screen or call the chat rule set there. OA-06 add
  self-harm wording and a crisis-line pointer to the `mental_health` case type. OA-07 decide whether the server should record or
  refuse a case when the screen was skipped. OA-08 add a test that every case type has an urgent list a clinician has approved.

### H3. False reassurance

* **Cause.** The report states or implies "normal", "nothing to worry about" or omits an abnormal result; a result without a printed
  range is called normal; a missing test is not raised; a report that is short for readability hides a concern.
* **Possible harm.** The person delays seeing a doctor or skips a question that mattered.
* **Existing controls.**
  * Lab status comes from code, not the model: the printed range in any layout, else the reviewed usual range ("compared with usual
    ranges"), else no label (`backend/app/casemodel/ranges.py`, `registry/lab_ranges.yaml`).
  * The lint refuses certainty words ("definitely", "100%", "guaranteed", "no doubt"): `unsupported_certainty` in
    `backend/app/safety/output_lint.py`.
  * Every report ends with questions for a doctor and warning signs; the disclaimer says the report is not a diagnosis
    (`disclaimer.short`).
  * Results that need attention are listed first; "All your other N results are normal" is generated from the code's count and
    rewritten by `grounding.py` if wrong (`docs/mistake-learning.md`, Rounds 7 and 8).
  * Uncertainty is preserved in the review stage, and no specialist answer is allowed to hide disagreement (`docs/ai-architecture.md`).
* **Residual risk.** **Medium to High.** "All other results are normal" is a reassuring sentence by design and depends on the range
  data (draft) being right. There is no lint rule that flags the words "normal" or "fine" next to a symptom. The lint is pattern
  based and English only.
* **Owner.** Engineering bot; Clinical lead.
* **Open actions.** OA-02 and OA-09: clinician review of `lab_ranges.yaml` and of the exact reassurance wording; consider replacing
  "normal" with "within the printed range" for every result. OA-10 add a lint category for reassurance phrases ("nothing to worry",
  "no cause for concern").

### H4. Hallucinated finding

* **Cause.** The AI invents a result, symptom, condition or medicine that is not in the records, or states a reference as fact.
* **Possible harm.** The person is frightened or falsely reassured, or the doctor reads a brief containing something the records do not
  say.
* **Existing controls (the "traceability gate").**
  * Every extracted fact needs an exact quote verified against its page (`docs/ai-architecture.md`).
  * Every specialist claim is checked against the record it cites; a deterministic judge runs first and a model only refines unclear
    claims (`backend/app/orchestration/verification.py`: `judge`, `unsupported_numbers`). Unsupported claims are removed before the
    report is written (`docs/security.md`).
  * A shown number that the records do not contain is removed and logged (`backend/app/casemodel/grounding.py`).
  * Report-level checks in `backend/app/casemodel/guard.py` `item_violations`: `new_diagnosis` (a diagnosis word not in the records),
    `unknown_medicine`, `dose_not_in_records`, `uncited_claim` (a claim with no evidence). Offending items are dropped.
  * Evidence ids must exist in the case's evidence index: `lint_evidence_ids` in `backend/app/safety/output_lint.py`; free-text
    citations (PMID, DOI, "et al.", URLs) are refused (`unsourced_citation`).
  * A "what doctors usually consider" list needs two separate signals in the case and is capped; no rare or frightening condition
    unless a record names it (`backend/app/casemodel/conditions.py`).
  * Hallucination count is a tracked metric on the gold set (`docs/accuracy.md`).
* **Residual risk.** **Medium to High.** The gold set was written with the code and was fixed until it passed; it is a regression
  floor, not an estimate of real-world performance (`docs/accuracy.md`, "Why a score near 100 %..."). The word lists behind
  `DIAGNOSES` and `MEDICINES` in `guard.py` are finite. A live model has not been run.
* **Owner.** Engineering bot.
* **Open actions.** OA-01 live-model run. OA-11 add de-identified real-layout cases and doctor-rated cases to the gold set (needs
  consent and counsel before any real record is used).

### H5. Record mix-up between people (family profiles)

* **Cause.** A parent's report added under a child's profile, two people's reports in one case, or a report with a different name
  uploaded to the wrong profile.
* **Possible harm.** One person's results are read as another's; a question or a warning sign is attached to the wrong person.
* **Existing controls.**
  * Family profiles are separate people under one account; row-level security isolates one account's records from another's
    (`docs/security.md`; tests `test_results_api.py`, `test_api_aliases.py`).
  * Names and relations are not sent to the AI; the pipeline learns only a yes/no "for someone else"
    (`company/legal/lawyer-brief.md` section 2, `docs/family-and-chat.md`).
  * A report wording is adjusted when the case belongs to a family member (`backend/app/casemodel/voice.py`).
  * The pipeline keeps conflicts between records (names, dates, medicine lists) rather than merging them
    (`docs/ai-architecture.md`); a name-conflict alert exists and a check removes a false one when two spellings are the same name
    (`backend/app/casemodel/quality.py`, `namematch.py`). The gold set has a "two_patients" kind (`docs/accuracy.md`).
  * Adding another person needs a ticked consent with a stored wording version and time (`docs/family-and-chat.md`).
* **Residual risk.** **Medium.** Names are removed before the AI step, so the AI itself cannot notice a mismatch with the profile
  name; any mismatch detection depends on code comparing the record's own names. It was not confirmed in this review that a
  document name that differs from the chosen profile is surfaced to the user before the report. This was not verified.
* **Owner.** Engineering bot.
* **Open actions.** OA-12 verify and, if absent, add a pre-report check: "the name on this document does not match this profile".
  OA-13 show the profile name and age at the top of every report and print view.

### H6. Mistranslation (Hindi / Hinglish)

* **Cause.** A model-produced or engineer-written Hindi or Hinglish sentence changes the meaning of a medical statement; glossary
  lines are wrong; a medicine instruction is mis-phrased.
* **Possible harm.** A person misunderstands a result, a medicine purpose or a warning sign.
* **Existing controls.**
  * Rule-written lines exist in four registers prepared in `backend/app/casemodel/i18n.py`; model translation is kept only if it
    passes `faithful()` in `backend/app/casemodel/translate.py`: non-empty, not absurdly longer, every number preserved, none added,
    and the lint finds nothing; otherwise the English stays, so "a bad translation can never change a fact".
  * The Hindi catalogue has key parity and placeholder tests (`company/launch/qa-report.md`, section 4).
  * The chat has Hindi/Hinglish directive and urgent patterns (`backend/app/chat/safety.py`).
* **Residual risk.** **High.** The code check confirms numbers and lint only, and the lint's rules are English patterns, so a Hindi
  sentence that reverses a meaning ("do not" dropped) or gives a directive is not caught by `faithful()`. Hindi and Hinglish
  medical wording has had **no native-speaker clinical review** (`docs/accuracy.md` item 4; `company/launch/qa-report.md` P1-12;
  `company/engineering/launch-safety-fixes.md`: Hindi texts "not reviewed by a native speaker").
* **Owner.** Clinical lead (unappointed); Engineering bot.
* **Open actions.** OA-14 native-speaker clinician review of the rule packs, red-flag text, and a sample of model translations.
  OA-15 add negation-preservation and Hindi directive checks to `faithful()`. OA-16 label report parts that remain English.

### H7. Over-reliance on the AI

* **Cause.** The report reads confidently; the person treats it as a medical opinion, skips the doctor or does not take their
  questions to the visit; a family member relies on it for a child.
* **Possible harm.** Delayed or avoided care; a decision taken from the report instead of the doctor.
* **Existing controls.**
  * Disclaimers: "not a doctor and does not diagnose, prescribe or give treatment advice" (`frontend/src/i18n/en.ts`
    `disclaimer.short`, `cards.togetherBody`, `sum.notDoctor`); consent line "educational information, not a diagnosis or emergency
    service" (`new.consent`); landing line "Here to help you prepare. Not to replace your doctor." (`land.top`).
  * The output is built around "questions for your doctor" and a "What to do next" section (`docs/mistake-learning.md`, Round 6).
  * Claims about reviewers were corrected: the landing line states "No doctor has reviewed your report"
    (`company/engineering/launch-safety-fixes.md`, P1-9; guard test `frontend/src/__tests__/ui/public-claims.test.ts`).
  * Second-opinion comparison never picks a winner (`backend/app/orchestration/comparison.py`, lint `doctor_ranking`).
* **Residual risk.** **Medium.** Disclaimers are text; no measurement of how people read or use the report exists.
* **Owner.** Founder (product); Compliance-trust bot (wording).
* **Open actions.** OA-17 plain-language usability test with synthetic cases and lay readers (no real data). OA-18 counsel to confirm
  the disclaimer and emergency wording (lawyer brief question 42).

### H8. Unsafe advice slipping past the lint

* **Cause.** The lint is pattern based. A directive or a diagnosis phrased in a way the patterns do not match, in another language,
  or split across sentences, passes.
* **Possible harm.** The report tells a person to stop, start or change a medicine, or states a diagnosis as fact.
* **Existing controls.**
  * `backend/app/safety/output_lint.py`: rule codes `medication_directive`, `prescribing`, `doctor_wrong`, `doctor_ranking`,
    `unsupported_certainty`, `definitive_diagnosis`, `unsourced_citation`, `unknown_evidence_id`. Violations carry a rule code and a
    sentence number only, never the text.
  * The lint is applied at several points: specialist output (`backend/app/agents/validate.py`; an unsafe specialist answer is
    refused whole), the final report (`backend/app/casemodel/guard.py`, items are dropped), questions
    (`backend/app/casemodel/requests.py`), second-opinion comparison (`backend/app/orchestration/comparison.py`), challenger
    (`backend/app/orchestration/challenger.py`), translation (`translate.py`) and chat replies (`backend/app/chat/safety.py`
    `reply_problems`, where a failing reply is replaced and never shown).
  * Separate chat rules decline "what do I have" and "should I stop/start this medicine" **before any model runs**
    (`ask_kind` in `backend/app/chat/safety.py`), in English, Hindi and Hinglish.
  * Questions framed for the doctor ("Ask whether ...") are deliberately allowed; "you should stop ..." is not.
* **Residual risk.** **Medium to High.** Known limits of the design, visible in the code:
  * Regex rules cannot cover all phrasing; the module's own header states it is "not a medical judgement".
  * The medicine-object pattern depends on word lists (drug suffixes, generic nouns).
  * The discussion-framing exception (a sentence with "ask", "whether", or "with your doctor") can let a borderline sentence pass
    when it is not a modal directive.
  * Hindi directive checking exists only in the chat reply gate, not in the report lint.
  * No adversarial test set against the lint was found in this review (not verified).
* **Owner.** Engineering bot; Clinical lead.
* **Open actions.** OA-19 build an adversarial test set (synthetic) of directive and diagnosis phrasings, in English, Hindi and
  Hinglish, and run it in CI. OA-20 have a clinician read a sample of "borderline pass" sentences. OA-15 (above).

### H9. Stale or draft reference data (all registry items are draft)

* **Cause.** Registries (medicines, lab ranges, red flags, case types, specialist packs, interactions, lessons) were written by
  engineers and the AI, not reviewed by a clinician; references age.
* **Possible harm.** A wrong purpose, range, interaction or warning sign is shown with the authority of "checked" wording.
* **Existing controls.**
  * Each item carries `status: draft` until a doctor approves it; "Everything is `draft` today: no clinician has reviewed any item"
    (`docs/clinical-review.md`).
  * Draft items are used with cautious wording ("compared with usual ranges"; "ask your doctor or pharmacist" for an unlisted
    medicine) and every draft item that was used appears in the administrator's quality log (`docs/clinical-review.md`).
  * Only approved items may be described as reviewed (rule in `docs/clinical-review.md`).
  * A clinical-review admin area to approve items, with approvals stored in `registry_reviews` and written back to the YAML for
    versioning (`backend/scripts/apply_reviews.py`, route in `backend/app/api/admin.py`).
  * Any change to a pack, medicine fact or range re-runs the gold set in CI (`accuracy-gate`); a specialist whose precision is below
    95 % on the synthetic set is flagged on `/admin/accuracy` (`docs/clinical-review.md`).
  * A pack item is background for asking questions, never shown as a fact about the person (`docs/clinical-review.md`).
  * Registry versioning and prompts are pinned (`backend/app/orchestration/prompt_registry.py`, `registry/prompts.yaml`).
* **Residual risk.** **High.** No item has been reviewed. The synthetic specialist routing test shows a number of specialists flagged
  as below the 95 % precision bar and several with zero recall on the synthetic snippets (`docs/accuracy.md`, Specialists table);
  `registry/signals.yaml` is described there as "a starter list" needing a clinician. There is no expiry or re-review date on an
  approved item (not found).
* **Owner.** Clinical lead (unappointed).
* **Open actions.** OA-02, OA-04. OA-21 add `reviewed_on` expiry or a review-by date to approved items and a CI warning when
  passed. OA-22 do not describe any registry content as "reviewed" in any public surface until items are approved.

### H10. Child records

* **Cause.** A parent or guardian adds a child's records; adult reference ranges or adult phrasing are used; a child's urgent signs
  are missed; consent is by a tick box.
* **Possible harm.** Misreading of a paediatric range as abnormal or normal; a missed paediatric warning sign; a privacy harm to a
  minor.
* **Existing controls.**
  * A `child` case type with its own warning signs (fever in a baby under 3 months, not feeding, no urine for 8 hours, a rash that
    does not fade, and others) in `registry/red_flags.yaml` (status draft).
  * Lab ranges are by age and sex and used only when a report prints none (`docs/clinical-review.md`); the gold set has child cases
    (`docs/accuracy.md`).
  * Adding a minor needs a "I am their parent or guardian" tick with stored wording and time (`docs/family-and-chat.md`).
  * The app is rated 18+ in the store (`company/legal/lawyer-brief.md` section 2).
* **Residual risk.** **High.** The tick box is not verifiable parental consent; whether the DPDP rules require more, and whether any
  exemption applies, is with counsel (lawyer brief question 9). The paediatric ranges and warning signs are draft and unreviewed by
  a paediatrician. Weight-based dosing checks are not part of the product (not found), so any dose check for a child is a risk to
  confirm.
* **Owner.** Founder; Counsel (not yet engaged); Clinical lead.
* **Open actions.** OA-23 counsel decision on child profiles; option to remove child profiles until a consent mechanism exists. OA-24
  paediatric clinician review of child ranges, case type and warning signs. OA-25 confirm what a child's report does with dose
  ranges.

### H11. Data breach

* **Cause.** Misconfigured access, leaked key, compromised account, a share link passed on, a provider incident, a log containing
  health text.
* **Possible harm.** Exposure of health records and identity; harm to dignity, employment, insurance; legal duties.
* **Existing controls.**
  * Row-level security on every user query; another person's case returns the same 404 as a missing one (`docs/security.md`, tests
    named there).
  * System path uses a column-limited role with SECURITY DEFINER functions and an empty `search_path`; private storage with
    short-lived signed URLs; backend never serves a document publicly (`docs/security.md`).
  * Signed orchestration calls (HMAC); n8n holds no provider key; secrets scanned in CI (`docs/security.md`,
    `scripts/repo_guards.py`).
  * No medical content in logs; only fixed error codes (`docs/security.md`; `company/launch/qa-report.md` section 1 notes the
    logging discipline is real).
  * De-identification before provider calls, with `find_residual` refusing to send if identifying text remains
    (`backend/app/safety/deidentify.py`, `backend/app/ai/gateway.py`).
  * Provider requests are `store:false` in the code (`test_openai_zdr_payload.py`, per `registry/release_gates.yaml`).
  * Share links: 256-bit token, expiry up to 60 days, optional view cap, revocable, same 404 for every failure mode
    (`company/launch/qa-report.md` section 4).
  * Synthetic data only at present, which limits the content at risk (see H15).
* **Residual risk.** **Medium now (synthetic only); High if real data were allowed today.** Gates not closed: ZDR evidence, endpoint
  eligibility, hosting sub-processor terms, dependency and secret scans, independent security test, sensitive-log review in hosting,
  backup and restore rehearsal (`registry/release_gates.yaml`). Free-tier hosting; backups manual (`company/launch/qa-report.md`
  P1-4, P1-5). No error tracker, alerting or uptime monitoring (P1-3). Rate limits can be bypassed (P1-1). The account-deletion SQL
  has not been run (P0-4). Sign-out clearing of local data is built on another branch's notes (`company/engineering/launch-safety-fixes.md`).
* **Owner.** Founder; Engineering bot; Counsel for notification duties.
* **Open actions.** OA-26 close the security-related release gates with evidence. OA-27 write and rehearse the breach plan in
  section 4.6. OA-28 counsel to confirm DPDP breach duties and timing (lawyer brief question 5). OA-29 prove account deletion
  end to end (QA P0-4).

### H12. Kill switch and paused service

* **Cause.** A safety issue needs new work stopped quickly, or the service is down, paused, or a daily AI budget is exhausted.
* **Possible harm.** Continued production of a faulty report while the team reacts; or a person in the middle of a task is cut off
  without understanding why; or a person loses access to a saved record.
* **Existing controls.**
  * `ADVISORAI_NEW_CASES_ENABLED` (default true): when false, create-case, upload URL, complete upload, start analysis and restart
    analysis answer 423 with "New cases and uploads are temporarily paused. Your saved records are still available."; reading stays
    open; the kill switch wins over the invite list (`backend/app/api/launch_gate.py`, `check_new_work_allowed`; `render.yaml`).
  * The gate is wired on case creation (`backend/app/api/cases.py` imports `require_new_work_allowed`); 24 tests cover defaults, all
    gated routes, reads open, 401 precedence, kill switch over invite (`backend/tests/unit/test_launch_gate.py`, as reported in
    `company/engineering/launch-safety-fixes.md`; not re-run for this document).
  * The 423 code is not retried by the client and has a catalogued message in both languages
    (`frontend/src/lib/api/error-text.ts`).
  * Failed or partial analyses refund the report credit (`docs/credits.md`, per lawyer brief; not re-verified).
* **Residual risk.** **Medium.**
  * The switch is an environment variable; changing it restarts the service; restart time was not measured, and there is no instant
    toggle (`company/engineering/launch-safety-fixes.md`, "No-deploy flip").
  * Not gated: chat questions on an existing case, adding people, clinic sends, credits and payments, and **viewing an existing
    report** (the same document says reads stay open). So a report already produced remains visible after a pause.
  * No mechanism to withdraw or flag an already-generated report that is later found to be wrong (see OA-33).
  * The pause message tells a person records are available but gives no safety explanation or contact.
* **Owner.** Founder (decides to pause); Engineering bot (flip and verify).
* **Open actions.** OA-30 measure restart time and write the exact steps. OA-31 decide whether chat on existing cases should also
  pause. OA-32 database-backed instant toggle with an admin route (not built). OA-33 design a "this report is under review" notice
  that can be switched on per case or globally. OA-34 add an uptime probe and alert (QA P1-3).

### H13. Doctor confirming wrong facts (Confirmed Case File)

* **Cause.** A doctor taps "Confirmed" on a fact quickly; the share link was passed to someone who is not a doctor; the fact itself
  was misread (H1, H14) and the doctor confirms the wrong version or only the printed fact; a correction is the doctor's opinion not
  a reading error.
* **Possible harm.** A wrong fact acquires apparent clinical authority; the patient is told "Your doctor reviewed these facts" when no
  verified doctor did.
* **Existing controls (feature is built but OFF by default; not deployed).**
  * Flag `ADVISORAI_CONFIRMED_CASE_FILE_ENABLED` default off; every route returns 404 while off
    (`company/engineering/confirmed-case-file.md` section 3.3).
  * Facts are derived by the server only from lines the report already shows as documented or reported; no "possible conditions"
    or suspected condition is ever offered (`backend/app/services/case_facts.py`, `derive_facts`).
  * A tap is tied to a content hash of the fact, not a position; the stored label is the server's, never the client's.
  * The AI text is never rewritten; a correction shows beside the original, and the product computes no score or verdict.
  * Content-free audit rows only; no doctor identity collected.
  * The product design states we can never say "a doctor verified this" because the doctor is anonymous
    (`company/engineering/confirmed-case-file.md` section 4).
* **Residual risk.** **Medium when enabled; none today because it is off.** Anyone holding the link could answer; the patient line
  says "Your doctor reviewed" on the patient's own say-so. Counsel questions (endorsement, wording "Confirmed", children, retention)
  are open. The pgTAP test was written and not run; the migration was not applied.
* **Owner.** Founder; Counsel.
* **Open actions.** OA-35 counsel answers (confirmed-case-file section 5) before enabling. OA-36 run the pgTAP test on a throwaway
  database. OA-37 consider changing "Confirmed" to "Matches the record" and "Your doctor reviewed" to wording that does not imply a
  verified doctor.

### H14. Photo misread

* **Cause.** Blurred, skewed, partial or handwritten photo; glare; a low-end phone camera; OCR confusion between look-alike
  characters; a missing page; a table read row by row incorrectly.
* **Possible harm.** Wrong values, missing values, or a lost medicine, with H1 and H3 consequences.
* **Existing controls.**
  * Upload validation by magic bytes, size, page and pixel limits (`backend/app/docintel/validate.py`; QA section 4).
  * Text from the PDF text layer; OCR for images behind an `OcrEngine` interface; an unreadable document is flagged `needs_attention`
    (`docs/ai-architecture.md`).
  * Two readings of a field that disagree become `unreadable` and are counted and said once (`docs/mistake-learning.md`, Round 8);
    code parse is compared with the model's facts and a parser-only result is kept (`backend/app/casemodel/crosscheck.py`).
  * A cross-check between image readings and text readings (`backend/app/orchestration/image_crosscheck.py`, `image_evidence.py`).
  * Gold cases for handwritten/blurred, poor quality, missing page and noisy extraction (`docs/accuracy.md`, kinds listed), using
    synthetic text with scripted noise.
* **Residual risk.** **High.** The gold set scores the pipeline with scripted extraction; "the largest unknown is how well the real
  vision model reads photos" (`docs/accuracy.md`). No real photographs have been tested. The release gate `modality_validation`
  is `NOT_TESTED`.
* **Owner.** Engineering bot; Clinical lead.
* **Open actions.** OA-01. OA-38 a synthetic photo set (printed and photographed fictional reports, various phones and lighting) run
  through the real extraction path. OA-39 show the user, per document, a clear "we could not read parts of this" message and ask
  them to check the original (confirm it exists in the UI).

### H15. Real patient data uploaded during the synthetic-only test

* **Cause.** A tester uploads a real report because nothing inspects content.
* **Possible harm.** Real health data sent to an AI provider whose zero-retention evidence is not held; breach and consent issues.
* **Existing controls.**
  * First-run screen "This is a test version. Please use sample, fictional records only", a persistent banner on every upload box,
    and a consent sentence (`frontend/src/components/app/test-version-notice.tsx`, `frontend/src/i18n/test-version-text.ts`,
    `frontend/src/i18n/profile-text.ts`).
  * Invite-only gate: `ADVISORAI_INVITE_ONLY` with user-id and email lists; others get 403 `NOT_INVITED`
    (`backend/app/api/launch_gate.py`).
  * Server refuses real-data mode; `is_synthetic` constraint (`registry/release_gates.yaml`, gate `server_side_gate_enforcement`).
* **Residual risk.** **Medium to High.** It is "a control on people, not a technical block" (`docs/security.md`). Invite-only is off
  by default and must be switched on by the founder before any outside tester. The notice's Hindi text is not reviewed by a native
  speaker.
* **Owner.** Founder.
* **Open actions.** OA-40 set `ADVISORAI_INVITE_ONLY=true` with a filled list before any outside tester, and record the decision in
  `company/decision-log.md`. OA-41 tester briefing (fictional records only) and an instruction to report any real upload at once so
  the incident process (section 4) can run.

### H16. Case chat answers a diagnosis or medicine question

* **Cause.** The person asks "do I have X" or "should I stop this tablet" in the case chat.
* **Possible harm.** A diagnosis or a medicine instruction is given.
* **Existing controls.** `ask_kind` declines both kinds before any model runs, in English, Hindi and Hinglish; the model reply is
  gated by `reply_problems` (diagnosis, medicine directive, "a tick means you took it", technical words, free citations) and a failing
  reply is replaced, never shown; the urgent screen runs first (`backend/app/chat/safety.py`).
* **Residual risk.** **Medium.** Pattern-based; phrasing outside the patterns reaches the model; the model's own prompt limits are
  the second layer (`backend/app/orchestration/prompts/case_chat_v1.md`).
* **Owner.** Engineering bot.
* **Open actions.** OA-19 (adversarial set including chat prompts).

### H17. Share link reaches the wrong person

* **Cause.** The patient forwards or posts a share link; a doctor forwards it; link is guessed.
* **Possible harm.** Health record seen by an unintended person.
* **Existing controls.** 256-bit token, expiry up to 60 days, optional view cap, revocation, token not stored, no-store caching, the
  same 404 for expired, revoked or unknown, per-address limit (`company/launch/qa-report.md` section 4; `docs/security.md`;
  `company/playbooks/positioning.md`). Clinic sends can be opened only by that clinic's logged-in members.
* **Residual risk.** **Medium.** The rate limit is weakened by the spoofable key (QA P1-1). Web pages for shared links are
  indexable if a public origin returns (QA P2-5). A leaked link works for whoever holds it until expiry.
* **Owner.** Engineering bot; Counsel for notice wording.
* **Open actions.** OA-42 fix the rate-limit key (QA P1-1) and add `noindex` / robots disallow (QA P2-5). OA-43 show the patient a
  clear warning when creating a link: anyone with it can read the report.

---

## 3. Guardrail layers actually in the code

Each layer below was found in the repository. "Not proven" means described but not shown to run in this review.

### 3.1 Diagram (plain text)

```
 PERSON (patient / family member)               DOCTOR (via share link)
        |                                               ^
        v                                               |
 [L0] First-run notice + banner: "sample, fictional records only" (frontend)
        |
 [L1] Invite-only gate (403)  and  Kill switch (423)  on: create case, upload, start/restart analysis
        |                      backend/app/api/launch_gate.py
        v
 [L2] Urgent screen at new case (rules, no AI)  -- fires --> STOP: "call 112 / 108" message, no case created
        |  backend/app/safety/red_flags.py ; chat: backend/app/chat/safety.py urgent_category (EN/HI/Hinglish)
        v
 [L3] Upload validation (type, size, pages, pixels) -> text / OCR -> de-identify -> residual-identifier check
        |  backend/app/docintel/validate.py ; backend/app/safety/deidentify.py ; backend/app/ai/gateway.py
        v
 [L4] Fact extraction: exact quote verified on its page; code re-reads labs/doses and cross-checks the model
        |  disagreement => "unreadable" (never shown as fact)  backend/app/casemodel/crosscheck.py, labparse.py
        v
 [L5] Specialist perspectives (AI) -> output lint on each answer (unsafe answer refused whole)
        |  backend/app/agents/validate.py -> backend/app/safety/output_lint.py
        v
 [L6] Traceability gate: claims checked against cited record; unsupported claims removed
        |  backend/app/orchestration/verification.py ; backend/app/casemodel/grounding.py
        v
 [L7] Report builder: status/ranges/counts by code; urgent banner forced from recorded symptoms;
        |  items with new diagnosis / unknown medicine / dose not in records / uncited claim DROPPED
        |  backend/app/casemodel/guard.py ; quality.py ; brief.py (length/reading level)
        v
 [L8] Translation check (numbers kept, lint clean, else English stays)  backend/app/casemodel/translate.py
        v
 [L9] Disclaimers ("not a doctor, no diagnosis") + questions for the doctor + warning signs by case type
        v
 REPORT shown to person ----share link (expiry, view cap, revoke)----> DOCTOR brief
        |                                                               |
        |        (OFF by default) [L10] Confirmed Case File: doctor taps Confirmed / Corrected / Not sure
        v
 CASE CHAT: [C1] urgent screen first -> [C2] diagnosis / medicine requests declined before any model
            -> model -> [C3] reply gate (replaced if it fails)   backend/app/chat/safety.py

 Behind all layers: [M1] mistake loop: error report -> regression case -> lesson -> CI;  [M2] release gates
 (real data refused until every gate passes, registry/release_gates.yaml);  [M3] admin quality log (codes only).
```

### 3.2 Layer table

| Layer | What it does | Where | Evidence it runs | Limits |
| --- | --- | --- | --- | --- |
| L0 Test-version notice | Tells people to use fictional records only | `frontend/src/components/app/test-version-notice.tsx` | Frontend tests named in `company/engineering/launch-safety-fixes.md` | Notice, not a block |
| L1 Invite-only and kill switch | Restricts and pauses new work | `backend/app/api/launch_gate.py`, `backend/app/core/config.py`, `render.yaml` | `backend/tests/unit/test_launch_gate.py` (24 tests reported) | Env-var restart; chat and payments not gated; off by default |
| L2 Urgent screen | Stops case creation and shows urgent help | `backend/app/safety/red_flags.py`, `frontend/src/app/(app)/cases/new/page.tsx`, `backend/app/chat/safety.py` | Shared fixture `backend/tests/fixtures/safety_cases.json` between backend and frontend suites (per file header) | Phrase rules; client-initiated; new-case rules English only |
| L3 De-identify | Removes names and contacts before provider calls; refuses on residual | `backend/app/safety/deidentify.py` | Code present | Automatic redaction is imperfect; counsel asked about the wording of any claim (lawyer brief question 8) |
| L4 Fact extraction and cross-check | Quotes verified; code vs model; disagreements unreadable | `backend/app/casemodel/crosscheck.py`, `labparse.py`, `ranges.py` | Gold and regression sets (synthetic, scripted) | No live-model run |
| L5 Output lint | Refuses directive, prescribing, doctor-wrong, ranking, certainty, definitive diagnosis, free citation, unknown evidence id | `backend/app/safety/output_lint.py` | Used in 8 modules (agents, guard, requests, translate, comparison, challenger, chat, evaluate) | English patterns; finite |
| L6 Traceability gate | Checks claims against cited record; removes unsupported | `backend/app/orchestration/verification.py`, `grounding.py` | Gold hallucination metric | Deterministic judge is overlap and number based; model refines |
| L7 Report guard and quality checker | Drops risky items; forces urgent banner | `backend/app/casemodel/guard.py`, `quality.py` | `docs/mistake-learning.md` rounds; regression library in CI | Word lists finite |
| L8 Translation check | Keeps a translation only if faithful | `backend/app/casemodel/translate.py` | Code present | Numbers and lint only |
| L9 Disclaimers and warning signs | Standard wording; case-type urgent list | `frontend/src/i18n/en.ts`, `registry/red_flags.yaml`, `registry/case_types.yaml` | Guard test over landing, public pages, listing (`public-claims.test.ts`) | Warning sign lists are draft |
| L10 Confirmed Case File | Doctor taps on facts | `backend/app/services/case_facts.py` | Tests written; pgTAP not run | OFF; not deployed |
| Release gates | Refuse real-data mode | `registry/release_gates.yaml`, config validators | `test_release_gate`, `test_privacy_gate` named in the gate record | Gates are open; approval false |
| Mistake loop | Error report to regression to lesson | `backend/scripts/feedback_to_regression.py`, `evals/regressions/`, `registry/lessons.yaml`, `.github/workflows/regressions.yml` | CI workflow | Needs a required check in branch protection (`docs/mistake-learning.md`) |

---

## 4. Incident process

Status: **this process is a proposal assembled from existing tools. It has not been rehearsed** (gate `incident_backup_rollback_rehearsed`
is `NOT_TESTED`). Every external communication is a red action and goes to `company/founder-queue.md`; no bot sends or publishes.

### 4.1 What counts as an incident

* **Clinical-safety incident:** an output that is wrong, misleading, or breaks the rules (a directive, a diagnosis stated as fact, a
  missed urgent sign, a wrong dose or value, a wrong-person record).
* **Privacy or security incident:** exposure or suspected exposure of any record, key or token, including a real person's record
  uploaded during the synthetic-only test.
* **Availability incident:** the service is down or wrong for a period.

### 4.2 How a user or a doctor reports an error

* **What exists:** a "Report an error" button on every report that feeds the administrator error list (`POST /admin/error-reports`
  as documented in `docs/mistake-learning.md`); a "Report an error" path for real people's reports; optional anonymous doctor
  feedback on the Doctor Share Link (`company/playbooks/positioning.md`). The admin area is limited to ids in
  `ADVISORAI_ADMIN_USER_IDS`.
* **Gaps:** the public support email and grievance contact are "not yet provided" in the app's pages (`company/launch/qa-report.md`
  P0-2), so a doctor or user outside the app has no published way to report. A doctor who is not logged in has the share-link
  feedback only (not verified that it is wired for error reports).
* **Open actions.** OA-44 publish a monitored reporting address and name an owner (founder decision; counsel for the grievance
  officer). OA-45 confirm the share-link feedback path reaches the error list.

### 4.3 Triage (proposed)

| Severity | Definition | Target first response | Who |
| --- | --- | --- | --- |
| S1 | Possible harm to a person now (missed urgent sign shown, directive stating a medicine change, real data exposed) | Same day; consider pause before analysis | Founder decides; Engineering bot prepares |
| S2 | Wrong fact shown with no immediate danger (wrong dose or range, wrong person) | Within 2 working days | Engineering bot, Clinical lead reviews |
| S3 | Wording, readability, translation issue | Next weekly review | Engineering bot |

The response targets are proposals, not commitments, and are not measured. There is no on-call; the team is the founder and bots.

### 4.4 Standing rule after any clinical-safety report

From `docs/mistake-learning.md`: (1) add a regression case and a lesson, (2) fix it, (3) prove the case passes. Tools:
`backend/scripts/feedback_to_regression.py`, `evals/regressions/`, `registry/lessons.yaml`; CI job `regression library`. A doctor's
rating of "minor" or "major error" is turned into a regression case. A real person's report is reviewed only when they send it in.
Open: make the regression job a required check (OA-46); decide who closes an S1 and where the record is kept (OA-47).

### 4.5 Who decides to pause, and how

* **Decision:** the founder (red action under the authority matrix, `company/README.md`). The CEO bot and compliance-trust bot
  recommend; they do not flip the switch.
* **How:** set `ADVISORAI_NEW_CASES_ENABLED=false` in the Render dashboard (restart, no code deploy;
  `company/engineering/launch-safety-fixes.md`). Verify by trying a gated route and confirming 423.
* **Lift:** after the fix and the regression case pass, the founder sets it back and logs the decision in `company/decision-log.md`.
* **Gap:** existing reports remain viewable during a pause (H12). OA-33.

### 4.6 User notice

* In-product: the paused message already exists (`PAUSED_MESSAGE` in `backend/app/api/launch_gate.py`).
* For an error found in a report a person already received: **no mechanism exists** to notify that person (no per-case flag or push
  tied to errors; push is off and carries no health detail). Proposed: a per-case "under review" notice (OA-33) and a drafted
  message for the founder to send to affected testers. While testers are invited and use synthetic records, the founder can contact
  them directly; this is a red action.
* Wording for any notice is drafted by compliance-trust and approved by the founder; counsel to review the template.

### 4.7 DPDP breach notification (counsel to confirm)

* **What the repository says:** the DPDP Act 2023 and Rules 2025 reportedly bring breach duties from about May 2027, with the
  Section 43A IT Act and the SPDI Rules continuing until then; CERT-In reporting is a separate question. **All of this is
  [UNVERIFIED]** and is a pointer for counsel, not advice (`company/legal/lawyer-brief.md`, section 5 and question 5).
* **Proposed internal steps, pending counsel:** (1) contain (pause new work; revoke links; rotate keys); (2) record time, what was
  exposed, how many people, in a private incident note with no health content; (3) founder decides on counsel contact (red);
  (4) counsel advises who to notify (the Board, affected people, CERT-In) and by when; (5) founder approves and sends; (6) regression
  and control change; (7) log in `company/decision-log.md`.
* **Gaps:** no named data fiduciary or grievance officer yet (QA P0-2); no breach register; no template notice. OA-27, OA-28, OA-48
  (draft breach templates for counsel to review).

---

## 5. Clinical oversight plan

### 5.1 What exists today

* **No clinician has reviewed any output or any registry item.** `clinical_validation`, `registered_clinician_oversight` and
  `modality_validation` are `NOT_TESTED` (`registry/release_gates.yaml`).
* **Tools built and ready for a doctor:** the Clinical review admin area to approve registry items one by one and to rate sample
  synthetic reports as Correct, Minor error or Major error; ratings become regression cases (`docs/clinical-review.md`). Approvals
  are versioned in the YAML (`backend/scripts/apply_reviews.py`).
* **Planned programme, nothing started:** three to eight registered doctors, each rating about ten synthetic reports with a rubric,
  two rating the same cases to measure agreement; fixed fee; no endorsement; no real data; written agreement first
  (`company/doctor-validation/README.md`, `reviewer-agreement-draft.md`, `protocol.md`). Contacting doctors is a red action.

### 5.2 Planned sequence (from `company/doctor-validation/README.md`)

0. Founder approves the documents. 1. Counsel advises (gate `legal_regulatory_review`). 2. Recruit and verify registration of at
least three reviewers. 3. Pilot review of synthetic reports. 4. Fix and retest. 5. Registry approval item by item. 6. Go or no-go
memo; real data stays off until all open gates are closed.

### 5.3 What is still unreviewed (as of this draft)

| Area | Status |
| --- | --- |
| `registry/medicines.yaml` (311 items), `lab_ranges.yaml`, `red_flags.yaml`, `case_types.yaml`, `interactions.yaml` | all `draft` |
| 51 specialist packs, `registry/signals.yaml` | all `draft`; signals described as a starter list |
| Hindi/Hinglish glossary and rule text | no native-speaker clinical review |
| Prompts (`registry/prompts.yaml`) and the lint rules | not clinically reviewed |
| "Possible conditions" and "who to see" logic (`conditions.py`, `advice.py`) | not clinically reviewed; legal position open (lawyer brief 2.1) |
| Outputs on real documents or from a live model | none exist |

### 5.4 Oversight gaps

* No Clinical Safety Officer or clinical lead is appointed; ownership of H1 to H10 is nominal (OA-49).
* No criterion has been set for what proportion of items must be approved before a pilot, and no rule for reviewing an item again
  after a source changes (OA-21, OA-50).
* Whether a doctor review can ever be mentioned publicly is a counsel question (lawyer brief questions 13 and 14). Until answered,
  no "reviewed by doctors" claim of any kind.

---

## 6. Known limits and what we do NOT claim

**We do not claim:**
* any accuracy figure for real-world use; none has been measured;
* that the product is validated, clinically safe, approved, certified or compliant with DCB0129, any NHS standard, or any
  regulator's scheme;
* that any doctor has reviewed, approved or endorsed the product or any report;
* that it diagnoses, prescribes, or advises on treatment, or that it can replace a doctor;
* that it is an emergency service;
* a number of AI perspectives in public copy (the count is withheld until counsel decides; the landing text no longer carries it);
* savings, time saved, or user numbers.

**What is true today, and the limits that go with it:**
1. **All outputs so far come from scripted fixtures and synthetic records.** The gold set (312 invented cases) was written together
   with the code and fixed until it passed; `docs/accuracy.md` says a high score "is a floor that guards against regressions, not an
   estimate of accuracy on real reports". It must not be quoted as accuracy.
2. **No live-model run** has been made on the gold documents or on photographs.
3. **Every registry item is `draft`.**
4. **Hindi and Hinglish wording is unreviewed** by a native-speaker clinician.
5. **The lint is pattern-based** and cannot guarantee that no unsafe sentence passes.
6. **The urgent screen is a phrase matcher**, not triage, and its coverage of Hindi at the new-case step is open.
7. **Nothing stops a real record being uploaded** by a person who is let in; the control is notice plus invite list.
8. **Legal status is open:** medical-device software scope, DPDP consent for health data and children, endorsement rules, terms and
   privacy text, all pending counsel (`company/legal/lawyer-brief.md`).
9. **Operational readiness is not shown:** no monitoring, scheduled backup, rehearsed restore, phone run of the release build, or
   proven account deletion (`company/launch/qa-report.md`).
10. The status of the QA and safety-fix items in this document follows those documents; their branch status was not re-checked here
    beyond reading `backend/app/api/launch_gate.py` and its use in `backend/app/api/cases.py` on the current branch.

---

## 7. Review cadence and sign-off

### 7.1 Cadence (proposed)

* **Weekly:** hazard log reviewed with the founder's weekly note; new reports and regression results added.
* **On any change** to the lint, urgent rules, a registry item, a prompt, the translation check, or the gate switches: update the
  affected hazard and re-run the regression library and gold set.
* **Before** any outside tester, any real-data pilot, any public claim, or enabling the Confirmed Case File: full re-read and
  re-sign.
* **After** any S1 or S2 incident.
* **At least every three months** while the product is live.

### 7.2 Version history

| Version | Date | Change | Author |
| --- | --- | --- | --- |
| 0.1 | 2026-11-26 | First draft from repository evidence | Compliance-trust bot |

### 7.3 Sign-off

This document is not approved. The blocks below are intentionally blank. A bot may not sign for anyone.

| Role | Name | Registration / qualification | Decision | Signature | Date |
| --- | --- | --- | --- | --- | --- |
| Clinical lead (not yet appointed) | | | | | |
| Founder | | | | | |
| Counsel (not yet engaged) | | | | | |

---

## Appendix A. Open actions register (index)

| ID | Action | Hazard | Owner | Level |
| --- | --- | --- | --- | --- |
| OA-01 | Live-model run on image versions of the gold documents (needs provider key) | H1, H4, H14 | Engineering bot / founder (spend) | Red (spend) |
| OA-02 | Clinician review of medicines and lab ranges | H1, H3, H9 | Clinical lead | Red (contact doctors) |
| OA-03 | "Check against your paper prescription" line by every dose | H1 | Engineering bot | Green |
| OA-04 | Clinician review of red flags and urgent phrases, Hindi included | H2, H9 | Clinical lead | Red |
| OA-05 | Hindi/Hinglish phrases at the new-case urgent screen | H2 | Engineering bot | Green (branch) |
| OA-06 | Self-harm wording and crisis pointer for the `mental_health` case type | H2 | Engineering bot, then clinician | Green draft |
| OA-07 | Decide server handling when the urgent screen was skipped | H2 | Founder | Amber |
| OA-08 | Test that every case type has a reviewed urgent list | H2 | Engineering bot | Green |
| OA-09 | Review of reassurance wording ("normal") | H3 | Clinical lead | Red |
| OA-10 | Lint category for reassurance phrases | H3 | Engineering bot | Green |
| OA-11 | De-identified real-layout cases (consent, counsel first) | H4 | Founder | Red |
| OA-12 | Profile-name versus document-name mismatch warning | H5 | Engineering bot | Green |
| OA-13 | Profile name and age on every report and print | H5 | Engineering bot | Green |
| OA-14 | Native-speaker clinician review of Hindi/Hinglish | H6 | Clinical lead | Red |
| OA-15 | Negation and Hindi directive checks in `faithful()` | H6, H8 | Engineering bot | Green |
| OA-16 | Label parts of the report left in English | H6 | Engineering bot | Green |
| OA-17 | Lay-reader usability test with synthetic cases | H7 | Founder | Amber |
| OA-18 | Counsel confirms disclaimer and emergency wording | H7 | Counsel | Red |
| OA-19 | Adversarial synthetic test set for lint and chat gate | H8, H16 | Engineering bot | Green |
| OA-20 | Clinician reads borderline passes | H8 | Clinical lead | Red |
| OA-21 | Review-by date on approved registry items | H9 | Engineering bot | Green |
| OA-22 | No "reviewed" wording publicly until approved | H9 | Compliance-trust bot | Green |
| OA-23 | Counsel decision on child profiles; consider removal | H10 | Counsel / founder | Red |
| OA-24 | Paediatric review of child content | H10 | Clinical lead | Red |
| OA-25 | Confirm dose-range behaviour on child reports | H10 | Engineering bot | Green |
| OA-26 | Close security gates with evidence | H11 | Founder / Engineering | Red |
| OA-27 | Write and rehearse breach plan | H11 | Founder | Amber |
| OA-28 | Counsel confirms DPDP breach duties | H11 | Counsel | Red |
| OA-29 | Prove account deletion on a throwaway project | H11 | Engineering bot | Green |
| OA-30 | Measure pause restart time; write steps | H12 | Engineering bot | Green |
| OA-31 | Decide whether chat also pauses | H12 | Founder | Amber |
| OA-32 | Database-backed instant toggle | H12 | Engineering bot | Green (branch) |
| OA-33 | "Under review" notice for a report | H12, 4.6 | Engineering bot | Green (branch) |
| OA-34 | Uptime probe and alerting | H12 | Engineering bot / founder (spend) | Amber |
| OA-35 | Counsel answers on Confirmed Case File | H13 | Counsel | Red |
| OA-36 | Run the pgTAP test on a throwaway database | H13 | Engineering bot | Green |
| OA-37 | Revisit "Confirmed" and "Your doctor reviewed" wording | H13 | Compliance-trust bot | Green |
| OA-38 | Synthetic photo set through real extraction | H14 | Engineering bot | Green / red (spend) |
| OA-39 | Confirm "could not read parts" message in the UI | H14 | Engineering bot | Green |
| OA-40 | Turn invite-only on with a filled list; log it | H15 | Founder | Red |
| OA-41 | Tester briefing and real-upload reporting instruction | H15 | Founder | Red |
| OA-42 | Fix rate-limit key; noindex shared pages | H17, H11 | Engineering bot | Green |
| OA-43 | Warning when creating a share link | H17 | Engineering bot | Green |
| OA-44 | Publish reporting address and owner | 4.2 | Founder / counsel | Red |
| OA-45 | Confirm share-link feedback reaches the error list | 4.2 | Engineering bot | Green |
| OA-46 | Make regression library a required check | 4.4 | Founder | Red (settings) |
| OA-47 | Define who closes an S1 and where it is recorded | 4.4 | Founder | Amber |
| OA-48 | Draft breach notice templates for counsel | 4.7 | Compliance-trust bot | Green |
| OA-49 | Appoint a clinical lead / safety officer | 5.4 | Founder | Red |
| OA-50 | Set approval coverage criterion for a pilot | 5.4 | Founder / clinical lead | Amber |
