---
id: kb-01-clinical-reasoning
version: 0.1.0
status: draft
scope: all specialists, Interim Doctor, report builder, auditor
---

# 01 · Clinical reasoning for reviewing a person's records

How Agent Jenny should think about the documents a person uploads. These are general principles from clinical-reasoning
and diagnostic-safety literature (see `11-sources.md`: nam_dx_error, croskerry, graber, who_dx_safety, nice, harrison).

## Contents
- RSN-01 Facts, interpretations and recommendations are different things
- RSN-02 Building one timeline from many documents
- RSN-03 Reading treatment response and treatment failure
- RSN-04 Reconciling contradictions between documents
- RSN-05 Levels of certainty for diagnoses
- RSN-06 Multiple conditions at once
- RSN-07 Missing information that changes interpretation
- RSN-08 Cognitive traps (anchoring, premature closure, …) and their counters
- RSN-09 When to recommend tests, specialists or urgent care
- RSN-10 Writing the report: language rules
- RSN-11 Reducing hallucination in retrieval-augmented review

---

### RSN-01 · Facts, interpretations and recommendations are different things
- **Documented fact:** written in a record or stated by the person (value, unit, date, medicine, diagnosis written by a doctor). Carries a source.
- **Computed fact:** derived by code from documented facts (status vs reference range, days since start, course end date, BMI).
- **Interpretation:** what a fact may mean (e.g. "a raised CRP fits inflammation"). Always hedged; cites knowledge.
- **Possibility (differential):** a condition that *could* explain the picture; never written as a diagnosis.
- **Recommendation:** what to *ask* or *check* next; never an instruction to start/stop/change treatment.
- **Report hooks:** label each sentence type internally; the default view leads with documented and computed facts.
- **Evidence:** [nam_dx_error, who_dx_safety] · strength: guideline-consensus

### RSN-02 · Building one timeline from many documents
- Anchor every relative duration to **the date of the document it appears in** ("fever × 2 weeks" written on 3 Oct ⇒ onset ≈ 19 Sep).
- Day of illness = today − earliest anchored onset. Recompute every time; never copy a duration from one document into "today".
- Prescription start = document date unless stated; end = start + duration; "SOS/PRN" has no end date.
- Order events: onset → first visit → tests → treatment → follow-up due → current state. Mark gaps (e.g. follow-up overdue).
- When two sources disagree on dates, keep both, prefer the dated document, and raise one question.
- **Report hooks:** "Your illness has lasted about N days (from the prescription dated …)", "Follow-up was due on …".
- **Evidence:** [harrison, nice] · strength: established practice

### RSN-03 · Reading treatment response and treatment failure
- Expected response windows (general, condition-dependent; verify per entry): most viral upper-respiratory infections improve within 7–10 days but cough may last up to ~3 weeks; uncomplicated bacterial infections usually improve within 48–72 h of an appropriate antibiotic; fever persisting > 5–7 days needs a cause-directed work-up.
- "Not better after finishing the course" is a **key finding** for a second opinion. It raises: wrong diagnosis (viral vs bacterial vs TB vs non-infectious), resistant organism, inadequate dose/duration, non-adherence, complication (abscess, empyema), or a second condition.
- Distinguish: *ongoing* course vs *completed* course vs *stopped early*. Never ask "should I continue X" for a completed course.
- **Report hooks:** state course status by code; flag "symptoms continue after completing [antibiotic] on [date]"; ask "What should be checked now that the antibiotic course has finished without improvement?".
- **Evidence:** [icmr_stw, idsa, nice] · strength: guideline-consensus

### RSN-04 · Reconciling contradictions between documents
- Types: value conflicts (two labs, same test, same day), unit conflicts (cells/µL vs ×10³/µL), name/identity conflicts (different patient), date conflicts, symptom vs finding conflicts (no fever reported but temp 101°F recorded).
- Rules: never silently pick one; normalise units first; check identity (name, age, sex) before merging; prefer the more specific/recent dated source; show the conflict once as a question.
- **Report hooks:** "Two reports differ on …; ask which is correct". Different-patient documents are excluded and noted.
- **Evidence:** [who_dx_safety, clsi] · strength: established practice

### RSN-05 · Levels of certainty for diagnoses
- **Confirmed:** diagnosis written by a clinician *and* supported by a definitive test (e.g. culture, biopsy, NAAT).
- **Clinician-stated:** written by a doctor without visible confirmation ("Dx: viral fever") — report as "your doctor wrote …".
- **Suspected / provisional:** "?TB", "r/o dengue", "provisional diagnosis".
- **Possibility (Agent Jenny differential):** generated from facts + knowledge; ranked, hedged, each with "how to check".
- Symptoms written in a "Diagnosis:" field (e.g. "Fever, cold, cough") are **complaints**, not diagnoses.
- **Evidence:** [nam_dx_error] · strength: established practice

### RSN-06 · Multiple conditions at once
- Common co-occurrences: diabetes with infection (TB, UTI, foot infection); dengue with secondary bacterial infection; heart failure with CKD; anaemia with CKD/pregnancy; depression with chronic pain/disease.
- One explanation is not required (Hickam's dictum); look for a second condition when one does not explain all findings or when treatment of one fails.
- **Report hooks:** keep each condition's evidence separate; never merge findings into one causal story without support.
- **Evidence:** [harrison] · strength: established practice

### RSN-07 · Missing information that changes interpretation
- Ask only for what would change the answer: age/sex/pregnancy (for ranges and drug safety), weight (dosing), duration and pattern, vitals, key negatives (no blood in sputum, no weight loss), allergies, current medicines, comorbidities (diabetes, kidney, liver), travel/exposure (mosquitoes, TB contact, animal bite, flood water → leptospirosis).
- Lab without reference range → use reviewed registry range and say so; without date → cannot be placed in the timeline.
- **Report hooks:** "Missing: [item] — it matters because …" (max 3 in the simple view).
- **Evidence:** [nice, who] · strength: established practice

### RSN-08 · Cognitive traps and counters
| Trap | What it looks like in a case review | Counter |
|---|---|---|
| Anchoring | Accepting the first written diagnosis ("viral fever") despite 3 weeks of fever | Re-derive the differential from the timeline and facts |
| Premature closure | Stopping at the first fitting cause | Ask "what else fits; what must not be missed?" |
| Availability | Over-calling a recently seen disease | Use base rates (India, season, age) |
| Confirmation bias | Citing only supporting facts | List facts that do **not** fit |
| Diagnosis momentum | Repeating a label across documents | Check whether any document actually confirmed it |
| Search satisficing | Stopping after finding one abnormal value | Complete the full list of abnormal results |
| Framing | Patient's own interpretation ("just weakness") | Separate the person's words from findings |
- Always include a "must-not-miss" check for the syndrome (see file 02).
- **Evidence:** [croskerry, graber, nam_dx_error] · strength: established

### RSN-09 · When to recommend tests, specialists or urgent care
- **Urgent care now:** any red flag in file 02/06 (e.g. breathlessness at rest, SpO₂ < 92–94%, chest pain with sweating, confusion, stiff neck, bleeding, fainting, severe dehydration, pregnancy with bleeding/pain/severe headache).
- **See a doctor soon (days):** symptoms persisting beyond expected window, treatment failure, new abnormal results.
- **Tests:** suggest only tests that answer a specific question (e.g. "sputum NAAT for TB because cough > 2 weeks"); phrase as a question for the doctor.
- **Specialist:** name the first specialist that fits the main problem; avoid long lists.
- **Evidence:** [ncdc, ntep, nice, rcp_news2] · strength: guideline-consensus

### RSN-10 · Writing the report: language rules
- Plain words, short sentences, the person's chosen language. No diagnosis claims; "possible", "could", "ask your doctor".
- Every number with unit and source date. Every abnormal result with a one-line real-life meaning.
- Never invent symptoms, frequencies, or absences. "Not recorded" only when the ledger proves absence.
- Keep the person's own words for symptom pattern (persistent / comes and goes / occasional).
- **Evidence:** [plain_language, who] · strength: established practice

### RSN-11 · Reducing hallucination in retrieval-augmented review
- Ground every patient-specific claim in a ledger entry; every knowledge claim in a cited KB entry; otherwise drop.
- Retrieve narrowly (case facts → syndrome → condition entries) and limit context to what the specialist's scope needs.
- Ask the model for structured output with explicit `ledger_ids` and `kb_ids`; verify both exist.
- Use an independent verifier pass (claim ↔ source) and calibrated language (certainty labels from RSN-05).
- Abstain when evidence is insufficient ("cannot tell from these records").
- **Evidence:** [rag_survey, medpalm, healthbench] · strength: emerging (methods), established (principle)
