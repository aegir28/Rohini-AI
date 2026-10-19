# The patient-journey report (`report.v2`)

Agent Jenny prepares a person for a conversation with a doctor. It never diagnoses, prescribes, or tells anyone to
start, stop or change a medicine. This page describes how the report is built so that it follows that rule.

## Pipeline

1. **Sources.** Each uploaded document, plus the person's own description (a one-page source with the reserved id
   `own_description`, labelled "Your own description" and never presented as a doctor's record).
2. **Extraction and structuring** (`docintel/normalize.py`, `orchestration/context.py`). Every fact quotes a page.
   Medicine name, dose, frequency, duration and a *documented* purpose are read from the document's own words; a
   purpose is never inferred. A lab keeps its name apart from its result (`HbA1c`, `8.2 %`).
3. **All 51 specialists** run independently on the same case (`registry/agents.yaml`, `specialists.plan:
   all_enabled`). The `specialist_report.v1` contract is unchanged.
4. **Verification, cross-review, interim review, synthesis, questions** are unchanged in kind. Unsupported claims are
   removed; disagreements are kept, never settled.
5. **Journey analysis** (`orchestration/journey.py`, artifact `journey`). A deterministic builder turns the case
   context, the specialist reports, the cross-review and the synthesis into nodes. Each node has an id, a section and
   the ids it is derived from. No model writes a node.
6. **Report** (`orchestration/report.py`, `report.v2`, 12 sections) is rendered from the nodes. The traceability gate
   removes any statement that cannot be followed back to a verified fact on a page.

## The 12 sections

1 case summary · 2 what the records show · 3 medicines (one card each: dose, frequency, duration, documented reason,
related results, what is missing, the record's own quote) · 4 tests already done · 5 what is missing and why it
matters (what decision it affects, the question to ask) · 6 symptoms and treatment · 7 specialist review (counts of
completed / material concern / point to discuss / needs information / nothing to raise / could not be completed, and
the findings) · 8 important issues (high, medium, low) · 9 questions for the current doctor · 10 questions for a
second-opinion doctor · 11 sources · 12 what cannot be determined, and safety.

## Rules that keep it honest

* **Nothing is invented.** A reason for a medicine appears only if the record says it. A missing test appears only if
  a specialist raised it, or the curated background (`registry/clinical_context.yaml`) says doctors review that test
  with a medicine that is in the case. The background explains tests; it never states why a person takes a medicine.
* **Uncertainty is shown.** "Your records alone cannot show whether your symptoms fit your treatment" is said whenever
  it is true. A perspective that could not run is named in sections 7 and 12.
* **Outcome of a perspective** (`orchestration/outcomes.py`) is derived from its unchanged report. Repeating a record
  is not a finding. With no readable information at all, "nothing to raise" is counted as "needs information".
* **Questions** (`orchestration/journey_questions.py`) always end with a question mark, name something in this case
  (a medicine with its dose, a result, a gap, a symptom, a disagreement) and link to the nodes that caused them.
* **Wording** is linted for directives, and graded for reading level. The limits (8.0 overall, 10.0 per section) are
  unchanged. Names of medicines and tests copied from the person's own records are not counted as hard words,
  because they cannot be reworded.

## Tests

`tests/unit/test_journey_reports.py` runs seven fictional cases through the whole pipeline offline
(`tests/journey_cases.py`, `tests/journey_support.py`): diabetes demo, chronic disease with documented reasons,
medication-heavy with a conflict and an interaction concern, symptom-heavy, missing tests, insufficient data, and
conflicting records. `tests/unit/test_journey_units.py` covers the building blocks.
