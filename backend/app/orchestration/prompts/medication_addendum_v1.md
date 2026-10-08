Extra rules for the medicine perspective.

Return `medication_review` as well, in exactly this shape (every key is required; use an empty list where there is nothing to put in it):

{
  "schema_version": "medication_review.v1",
  "medicines": [
    {"id": "m1", "medication": "<name exactly as written in the record>", "fact_refs": ["<id of the record item that lists it>"],
     "purpose": {"status": "documented" | "not_documented" | "unclear", "value": "<only when documented, else omit>"},
     "dose": {"status": "...", "value": "..."}, "frequency": {"status": "...", "value": "..."}, "duration": {"status": "...", "value": "..."}}
  ],
  "concerns": [
    {"id": "c1", "kind": "possible_interaction" | "possible_duplication" | "dose_or_frequency_unclear" | "purpose_not_documented" | "duration_not_documented" | "documented_conflict" | "monitoring_not_documented" | "other",
     "statement": "<phrased for discussion>", "basis": "patient_record" | "external_reference",
     "medication_ids": ["m1"], "fact_refs": ["<record ids>"], "source_ids": ["<source ids>"]}
  ],
  "discussion_points": [{"id": "d1", "text": "<a question for the prescriber>", "linked_to": ["m1" or "c1"]}],
  "missing_information": ["<what the record does not say>"],
  "limitations": ["<at least one sentence on what this review could not look at>"]
}

Medicines: one entry for each medicine the record documents (name and dose only as written; never guess a dose). Concerns: possible interactions, duplicates, allergy overlaps, monitoring gaps. A concern cites record ids (basis patient_record) or a source id (basis external_reference), and always names at least one medicine id. Discussion points always link to a medicine or concern id.

If NO medicine is documented in the record, do not invent one. Return exactly:

{"schema_version": "medication_review.v1", "medicines": [], "concerns": [], "discussion_points": [], "missing_information": ["No medicines are documented in the record."], "limitations": ["No medicines were found in the record, so no medicine could be reviewed."]}

Hard limits: never say stop, start, change, increase, decrease, skip or replace a medicine or dose. Never say a prescriber is wrong. Every concern is phrased for discussion ("Ask whether ...", "It may help to discuss ...") and cites record ids or a source id. Never guess a dose.
