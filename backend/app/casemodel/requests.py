"""Missing records: what a person can ask a hospital or lab for, so the next review (and the next doctor) has it.

Most second opinions in India stall on the same thing: the papers are incomplete. The scan's report is there but not
the images, the images are there but not the report, a test was advised but its result was never collected, medicines
are mentioned but the prescription is missing. The rules already find these gaps; this module turns them into a short
list of records to ask for, in the person's language, which the app turns into a message they can send.

It only ever names a RECORD to collect. It never says what to do medically, never names a diagnosis, and never says a
test should be done: "the result of the X-ray" asks for something a record already says was advised."""

import re
from typing import Any, cast

from app.casemodel.entities import CaseModel
from app.casemodel.i18n import LANGS, Say, say
from app.safety.output_lint import lint_text

MAX_REQUESTS = 8
# A scan named the same way in a report and in an image is the same study ("MRI" and "MRI"), whatever the case.
_SPACE = re.compile(r"\s+")


def _modality(name: str) -> str:
    return _SPACE.sub(" ", name.strip()).casefold()


def _say_all(text: Say) -> dict[str, Any]:
    return {**{k: text.get(k, text.get("en", "")) for k in LANGS}, "translated": True}


def record_requests(case: CaseModel) -> list[dict[str, Any]]:
    """Each record once: `{text: {en, simple, hi, hinglish, translated}, kind, evidence}`, most useful first."""
    out: list[dict[str, Any]] = []
    seen: set[str] = set()

    def add(kind: str, text: Say, evidence: list[str]) -> None:
        key = _SPACE.sub(" ", text.get("en", "")).casefold()
        if not key or key in seen:
            return
        # The {what} slot came from a regex match on the record's own wording; the fixed template around it is
        # safe by construction, but the extracted phrase itself is still run through the same lint as any other
        # patient-facing text, so nothing unsafe reaches the list even in an unusual record.
        if lint_text(text.get("en", ""), "patient_fact"):
            return
        seen.add(key)
        out.append({"text": _say_all(text), "kind": kind, "evidence": list(dict.fromkeys(evidence))})

    # 1. what the rules found missing and that one record would close
    for g in case.gaps:
        if g.ask:
            add("prescription" if g.rule_id == "R06" else "result", cast(Say, g.ask), [g.id, *g.related])

    # 2. a scan with only one of its two halves: the images without their report, or the report without its images
    studies = [
        s for s in case.imaging if s.modality and s.modality.strip().lower() not in ("photo", "imaging")
    ]
    images = {_modality(s.modality) for s in studies if s.is_image}
    reports = {_modality(s.modality) for s in studies if not s.is_image}
    for s in studies:
        name = s.modality.strip()
        if s.body_part:
            name = f"{name} of the {s.body_part.strip()}"
        m = _modality(s.modality)
        if not s.is_image and m not in images:
            add("images", say("ASK", "images", what=name), [s.id])
        elif s.is_image and m not in reports:
            add("report", say("ASK", "report", what=name), [s.id])
    return out[:MAX_REQUESTS]
