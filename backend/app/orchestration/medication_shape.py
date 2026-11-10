"""The shape of a `medication_review.v1` answer: what the model is shown, and the narrow repairs allowed before the
strict contract judges it.

Live finding: the response schema for `medication_review` was an untyped object, so the model improvised compact
shapes (`"dose": "500 mg"`, `"purpose": ["documented", "type 2 diabetes"]`, `"purpose": null`, a concern without
`source_ids`) and the review was refused. Now:

* the model is SHOWN the real nested schema (`wire_schema`), including `DocumentedValue` and its status values;
* its answer is still judged by the unchanged `MedicationReview` contract and `validate_medication_review`;
* `normalize` is only a fallback, and repairs SHAPE only, from the case's own Medication record. It never writes a
  medication fact the record does not hold, and a value that disagrees with the record is left as the model wrote it,
  so the contract refuses it.
"""

import copy
import re
from collections.abc import Iterable
from typing import Any

from app.docintel.normalize import NormalizedFact
from app.schemas.case import CaseV1, Medication
from app.schemas.medication_review import DocumentedValue, MedicationReview

NO_MEDICINES_LIMITATION = "No medicines were found in the record, so no medicine could be reviewed."

# Review field -> the Medication record field that documents it.
_RECORD_FIELD = {"purpose": "indication", "dose": "dose", "frequency": "freq", "duration": "duration"}
_STATUSES = ("documented", "not_documented", "unclear")


def wire_schema(output_schema: dict[str, Any]) -> dict[str, Any]:
    """`output_schema` (the specialist output's JSON Schema) with `medication_review` described by the real
    MedicationReview schema and required. Used only for the medication specialist."""
    schema = copy.deepcopy(output_schema)
    review = MedicationReview.model_json_schema()
    defs = schema.setdefault("$defs", {})
    for name, body in review.pop("$defs", {}).items():
        defs.setdefault(name, body)
    defs["MedicationReview"] = review
    schema["properties"]["medication_review"] = {"$ref": "#/$defs/MedicationReview"}
    required = schema.setdefault("required", [])
    if "medication_review" not in required:
        required.append("medication_review")
    return schema


def review_when_no_medicines(raw: dict[str, Any] | None, case: CaseV1) -> dict[str, Any] | None:
    """The medication review of a case that documents NO medicine, when the model left it empty or incomplete.

    Only a review that holds no medicine, concern or discussion point is completed: the fixed schema version and,
    if the model gave none, the one fixed limitation sentence. Nothing else is invented, and a review that names a
    medicine, a concern or a discussion point is never touched (the strict contract still judges it). Cases that
    document a medicine are never completed this way."""
    if case.medications:
        return raw
    raw = dict(raw or {})
    if any(raw.get(k) for k in ("medicines", "concerns", "discussion_points")):
        return raw
    limits = raw.get("limitations")
    kept = [x for x in limits if isinstance(x, str) and x.strip()] if isinstance(limits, list) else []
    missing = raw.get("missing_information")
    return {
        "schema_version": "medication_review.v1",
        "medicines": [],
        "concerns": [],
        "discussion_points": [],
        "missing_information": [x for x in missing if isinstance(x, str) and x.strip()]
        if isinstance(missing, list)
        else [],
        "limitations": kept or [NO_MEDICINES_LIMITATION],
    }


def _key(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _strip_nulls(value: Any) -> Any:
    """An explicit null means "not given" in a model answer; the contract wants the key left out."""
    if isinstance(value, dict):
        return {k: _strip_nulls(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_strip_nulls(v) for v in value]
    return value


def _recorded(field: str, records: list[Medication]) -> list[str]:
    attr = _RECORD_FIELD[field]
    return [v for m in records if isinstance(v := getattr(m, attr, None), str) and v.strip()]


def _candidate(value: Any) -> tuple[str, str | None] | None:
    """(status, text) read out of a value the model wrote in a compact form, or None when it is not understood."""
    if isinstance(value, str):
        return (value, None) if value in ("not_documented", "unclear") else ("documented", value)
    if isinstance(value, list) and value and all(isinstance(x, str) for x in value):
        if value[0] in _STATUSES and len(value) <= 2:
            return value[0], (value[1] if len(value) == 2 else None)
        if len(value) == 1:
            return ("documented", value[0])
    return None


def _field(field: str, value: Any, records: list[Medication]) -> Any:
    """One of purpose / dose / frequency / duration as {"status", "value"}, or the model's value unchanged when it
    cannot be repaired without trusting it over the record."""
    recorded = _recorded(field, records)
    if value is None:  # left out or null: say what the record itself says, nothing more
        return {"status": "documented", "value": recorded[0]} if recorded else {"status": "not_documented"}
    if isinstance(value, dict):
        return value  # the contract's own shape: judged as it is
    read = _candidate(value)
    if read is None:
        return value
    status, text = read
    if status == "documented":
        if text and any(_key(text) == _key(r) for r in recorded):
            return {"status": "documented", "value": next(r for r in recorded if _key(r) == _key(text))}
        return value  # a value the record does not hold: left invalid
    if recorded:
        return value  # says "not documented" or "unclear" where the record documents it: left invalid
    return {"status": status}


def normalize(raw: dict[str, Any] | None, case: CaseV1) -> dict[str, Any] | None:
    """The model's `medication_review` with its SHAPE repaired from the case's Medication record, or as it was.

    Never adds or changes a medication fact: a purpose, dose, frequency or duration is taken from the record or left
    as the model wrote it; a value that conflicts with the record stays and fails the contract. Missing `source_ids`
    and `fact_refs` become empty lists (the contract still demands the evidence a concern's basis needs)."""
    if raw is None or not isinstance(raw, dict):
        return review_when_no_medicines(None, case)
    review: dict[str, Any] = _strip_nulls(raw)
    if not case.medications:
        return review_when_no_medicines(review, case)
    by_ref: dict[str, list[Medication]] = {}
    for m in case.medications:
        by_ref.setdefault(m.fact_ref, []).append(m)
    medicines = review.get("medicines")
    if isinstance(medicines, list):
        for entry in medicines:
            if not isinstance(entry, dict):
                continue
            refs = entry.get("fact_refs")
            records = [m for r in (refs if isinstance(refs, list) else []) for m in by_ref.get(str(r), [])]
            if not records:
                continue  # not a medicine of this case: the contract's validator refuses it
            for field in _RECORD_FIELD:
                entry[field] = _field(field, entry.get(field), records)
    concerns = review.get("concerns")
    if isinstance(concerns, list):
        for concern in concerns:
            if isinstance(concern, dict):
                concern.setdefault("source_ids", [])
                concern.setdefault("fact_refs", [])
    return dict(review)


# ── grounding: what the review says about a medicine must match what the record says ───────────────────────────
def _norm(text: str) -> str:
    """Lower case, one space between words, no space between a number and its unit ("500 mg" == "500mg")."""
    text = re.sub(r"\s+", " ", text.strip().lower()).rstrip(".")
    return re.sub(r"(\d)\s+([a-zµ%])", r"\1\2", text)


def conflict_details(
    review: MedicationReview, case: CaseV1, facts: Iterable[NormalizedFact]
) -> dict[str, list[str]]:
    """For each of the review's medicines whose purpose / dose / frequency / duration contradict the record, one fix
    per contradicting field, worded from the RECORD (never from the model's answer): what the record states, and
    which status to use. Empty when nothing contradicts.

    The record is the case's Medication entries plus the text and quote of the facts the entry cites. A claim is
    grounded when:
      * "documented": its value appears in a cited fact's text or quote, or equals the Medication entry's value;
      * "not_documented": the Medication entry has no value for it (the record is silent);
      * "unclear": the record does not give one single value for it.
    Anything else is a contradiction, never silently accepted. Entries that cite no fact of this case are left to
    `validate_medication_review`."""
    by_fact = {f.fact_id: f for f in facts}
    records: dict[str, list[Medication]] = {}
    for m in case.medications:
        records.setdefault(m.fact_ref, []).append(m)
    out: dict[str, list[str]] = {}
    for medicine in review.medicines:
        meds = [m for ref in medicine.fact_refs for m in records.get(ref, [])]
        cited = [by_fact[ref] for ref in medicine.fact_refs if ref in by_fact]
        if not meds and not cited:
            continue
        texts = [_norm(t) for f in cited for t in (f.label, f.snippet)]
        fixes: list[str] = []
        for field in _RECORD_FIELD:
            claim: DocumentedValue = getattr(medicine, field)
            shown = _recorded(field, meds)
            recorded = {_norm(v) for v in shown}
            stated = "; ".join(f'"{v}"' for v in shown)
            if claim.status == "documented":
                value = _norm(claim.value or "")
                if not (value in recorded or any(value in t for t in texts)):
                    fixes.append(
                        f"{field}: the record states {stated}; copy it exactly"
                        if shown
                        else f"{field}: the record does not state it; use status not_documented"
                    )
            elif claim.status == "not_documented":
                if shown:
                    fixes.append(
                        f"{field}: the record states {stated}; use status documented with that value"
                    )
            elif len(recorded) == 1:  # unclear, but the record gives one single value
                fixes.append(f"{field}: the record gives one value, {stated}; use status documented with it")
        if fixes:
            out[medicine.id] = fixes
    return out


def conflicts_with_record(
    review: MedicationReview, case: CaseV1, facts: Iterable[NormalizedFact]
) -> list[str]:
    """Ids of the review's medicines whose purpose / dose / frequency / duration contradict the record."""
    return list(conflict_details(review, case, facts))
