"""Doctor brief: a ONE-PAGE factual summary of a finished case, for a doctor the patient shares it with.

Pure and deterministic: no model, no network, no database. It reads the FROZEN case report
(`case_report.v3`) with the same discipline as `case_facts.derive_facts` (which it reuses): a fact is what
the RECORDS or the patient wrote, as written. It states what is known and what is missing. It never carries:

* the report's ranked "possible conditions", red flags, team findings or any suspected diagnosis;
* a verdict on a doctor (what a prescriber "should" have done);
* source links, evidence ids or long prose;
* advice about treatment.

Conditions appear only when the records state them (certainty "documented" or "reported"). Allergies are
listed when the records state them, and otherwise the brief says "none known" (`allergies_none_known`),
never a silent blank.
"""

import re
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.services.case_facts import derive_facts

MAX_REASON = 3
MAX_MEDICINES = 12
MAX_CONDITIONS = 8
MAX_ALLERGIES = 6
MAX_RESULTS = 8
MAX_DONE = 10
MAX_PENDING = 5
MAX_QUESTIONS = 5
MAX_LINE = 160


class BriefResult(BaseModel):
    """One abnormal result as the lab printed it: the value keeps its unit, the range is the printed range."""

    model_config = ConfigDict(extra="forbid")
    name: str
    value: str
    range: str | None = None
    date: str | None = None


class DoctorBrief(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: list[str] = Field(
        default_factory=list, description="Why the patient is going, in the patient's words."
    )
    medicines: list[str] = Field(default_factory=list, description="Name, dose, form, as written.")
    conditions: list[str] = Field(default_factory=list, description="Only as the records state them.")
    allergies: list[str] = Field(default_factory=list)
    allergies_none_known: bool = False
    results: list[BriefResult] = Field(default_factory=list, description="Key abnormal results only.")
    done: list[str] = Field(
        default_factory=list, description="Tests and papers already in the records, with dates."
    )
    pending: list[str] = Field(
        default_factory=list, description="What is not yet in the records, or still to come."
    )
    questions: list[str] = Field(
        default_factory=list, description="The patient's top questions for the doctor."
    )


def _en(text: Any) -> str:
    if isinstance(text, dict):
        return str(text.get("en") or text.get("simple") or "")
    return str(text) if isinstance(text, str) else ""


def _clean(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()[:MAX_LINE]


def _unique(items: list[str], limit: int) -> list[str]:
    seen: set[str] = set()
    out: list[str] = []
    for item in items:
        item = _clean(item)
        key = item.lower()
        if item and key not in seen:
            seen.add(key)
            out.append(item)
    return out[:limit]


def _dicts(value: Any) -> list[dict[str, Any]]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


def _reason(report: dict[str, Any], reason: str | None) -> list[str]:
    if reason and reason.strip():
        return [_clean(reason)]
    # Symptoms the patient reported ("you" or "both"), by plain name. Not those found only in records.
    spoken = [
        _en(s.get("label") or s.get("text")).split(",")[0]
        for s in _dicts(report.get("symptoms"))
        if s.get("from") in {"you", "both"}
    ]
    return _unique(spoken, MAX_REASON)


def _tests(report: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for group in _dicts(report.get("test_cards")):
        out.extend(t for t in _dicts(group.get("tests")) if t.get("name"))
    return out


def _results(report: dict[str, Any]) -> list[BriefResult]:
    flagged = [t for t in _tests(report) if t.get("colour") in {"amber", "red"} and t.get("value")]
    seen: set[tuple[str, str]] = set()
    out: list[BriefResult] = []
    for t in flagged:
        sig = (str(t["name"]).lower(), str(t["value"]))
        if sig in seen:
            continue
        seen.add(sig)
        out.append(
            BriefResult(
                name=_clean(str(t["name"])),
                value=_clean(str(t["value"])),
                range=_clean(str(t["range"])) if t.get("range") else None,
                date=_clean(str(t["date"])) if t.get("date") else None,
            )
        )
    return out[:MAX_RESULTS]


def _done(report: dict[str, Any]) -> list[str]:
    lines = [f"{t['name']} ({t['date']})" if t.get("date") else str(t["name"]) for t in _tests(report)]
    rx = report.get("prescription")
    if isinstance(rx, dict) and rx.get("date"):
        lines.append(f"Prescription dated {rx['date']}")
    return _unique(lines, MAX_DONE)


def _pending(report: dict[str, Any]) -> list[str]:
    lines: list[str] = []
    rx = report.get("prescription")
    follow_up = rx.get("follow_up") if isinstance(rx, dict) else None
    if isinstance(follow_up, dict) and follow_up.get("date"):
        lines.append(f"Follow-up date written: {follow_up['date']}")
    # Records still to be collected, as the report lists them: a fact about what is missing, never advice.
    lines.extend(_en(r.get("text")) for r in _dicts(report.get("record_requests")))
    return _unique(lines, MAX_PENDING)


def _questions(report: dict[str, Any]) -> list[str]:
    block = report.get("questions")
    current = _dicts(block.get("current")) if isinstance(block, dict) else []
    ranked = sorted(current, key=lambda q: -(q["score"] if isinstance(q.get("score"), (int, float)) else 0))
    return _unique([str(q.get("text") or "") for q in ranked], MAX_QUESTIONS)


def build_doctor_brief(report: dict[str, Any], *, reason: str | None = None) -> DoctorBrief:
    """The brief for `report`. `reason` is the patient's own words when given, else their own symptoms."""
    facts = derive_facts(report)

    def of(kind: str) -> list[str]:
        return [f["label"] for f in facts if f["kind"] == kind]

    allergies = _unique(of("allergy"), MAX_ALLERGIES)
    return DoctorBrief(
        reason=_reason(report, reason),
        medicines=_unique(of("medicine"), MAX_MEDICINES),
        conditions=_unique(of("condition"), MAX_CONDITIONS),
        allergies=allergies,
        allergies_none_known=not allergies,
        results=_results(report),
        done=_done(report),
        pending=_pending(report),
        questions=_questions(report),
    )
