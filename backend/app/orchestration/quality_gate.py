"""The last check before a report is published.

Everything upstream already refuses unsupported text (the claim verifier, the traceability gate, the output lint,
the image observation checks). This gate looks at the finished report as a whole, for the failures that only show
up there:

  image_claim_unsupported     a sentence about an image states a diagnosis or certainty a photograph cannot give
                              (FIXED: the sentence is removed; nothing is rewritten into something stronger)
  duplicate_finding           the same specialist point shown twice in the specialist section (FIXED: one is kept)
  image_finding_lost          an observation of an uploaded image is in the case but not in the report
  image_limits_missing        images were read but the report does not say what an image cannot show
  important_finding_lost      a high-importance specialist finding is not in the report
  question_not_specific       a question is generic, unlinked, or not a question
  false_reassurance           the report says perspectives "found nothing to raise" about a case with no
                              readable information at all

A fixable problem is fixed and counted. Anything left over is returned as a fixed code: the caller marks the report
`needs_review` (so it is never published as a clean final report) and the stage says why. No text is returned or
logged here, only codes and counts.
"""

import re
from collections.abc import Collection, Sequence
from dataclasses import dataclass, field

from app.orchestration.image_evidence import ImageEvidence, definitive_claim, unsupported_image_statement
from app.orchestration.journey_models import JourneyAnalysis
from app.orchestration.outcomes import interpretations
from app.orchestration.wire import make
from app.schemas.report import PatientReport, ReportItem, ReportSection
from app.schemas.specialist_report import SpecialistReport

_IMAGE_ID = re.compile(r"\bIMG-\d{3}\b")
_GENERIC_QUESTION = re.compile(
    r"^(?:should\s+i\s+be\s+(?:worried|concerned)|what\s+(?:tests?|should\s+i\s+do)|is\s+it\s+serious|"
    r"what\s+is\s+wrong\s+with\s+me|am\s+i\s+(?:ok|okay|fine))\b[^.?]{0,30}\??$",
    re.I,
)


@dataclass(slots=True)
class GateResult:
    report: PatientReport
    findings: list[str] = field(default_factory=list)  # codes that remain (empty = the report passes)
    fixed: dict[str, int] = field(default_factory=dict)


def _similar(a: str, b: str) -> bool:
    x, y = set(a.lower().split()), set(b.lower().split())
    return bool(x and y) and len(x & y) / max(len(x), len(y)) >= 0.85


def _duplicate_finding(number: int, item: ReportItem, kept: Sequence[ReportItem]) -> bool:
    if number != 7 or item.kind == "template" or not (item.meta or {}).get("by"):
        return False
    return any((j.meta or {}).get("by") and _similar(j.text, item.text) for j in kept)


def _about_image(item: ReportItem, image_fact_ids: Collection[str]) -> bool:
    meta = item.meta or {}
    if meta.get("role") == "image_limits":
        return False  # these say what an image cannot show; they make no claim
    if meta.get("role") in ("image_observation", "image", "image_crosscheck") or meta.get("image_id"):
        return True
    return bool(_IMAGE_ID.search(item.text)) or any(
        e.removeprefix("ev_") in image_fact_ids for e in item.evidence_ids
    )


def review(
    report: PatientReport,
    journey: JourneyAnalysis,
    *,
    reports: Sequence[SpecialistReport],
    removed_claims: Collection[str],
    images: Sequence[ImageEvidence],
    image_fact_ids: Collection[str],
) -> GateResult:
    findings: list[str] = []
    fixed: dict[str, int] = {}

    def fix(code: str) -> None:
        fixed[code] = fixed.get(code, 0) + 1

    sections: list[ReportSection] = []
    for section in report.sections:
        items: list[ReportItem] = []
        for item in section.items:
            if item.kind != "template" and (
                unsupported_image_statement(item.text)
                or (_about_image(item, image_fact_ids) and definitive_claim(item.text))
            ):
                fix("image_claim_unsupported")
                continue
            if _duplicate_finding(section.number, item, items):
                fix("duplicate_finding")
                continue
            items.append(item)
        if not items and section.items:
            items = [
                make(ReportItem, text="Nothing further is shown here.", kind="template", evidence_ids=[])
            ]
        sections.append(section.model_copy(update={"items": items}))
    checked = report.model_copy(update={"sections": sections})
    shown = [i for s in checked.sections for i in s.items]
    shown_evidence = {e for i in shown for e in i.evidence_ids}
    shown_ids = {i.id for i in shown if i.id}

    # images: what was seen must be shown, with what a photograph cannot show
    if any(
        f.removeprefix("ev_") not in {e.removeprefix("ev_") for e in shown_evidence} for f in image_fact_ids
    ):
        findings.append("image_finding_lost")
    if any(e.status == "ok" for e in images) and "unc_images" not in shown_ids:
        findings.append("image_limits_missing")

    # specialists: a high-importance point is never silently lost
    lost = any(
        f.importance == "high"
        and not unsupported_image_statement(f.statement)  # left out on purpose: an image cannot support it
        and not (set(f.fact_refs) & set(image_fact_ids) and definitive_claim(f.statement))
        and f"persp_{r.specialist}_{f.id}" not in shown_evidence
        for r in reports
        for f in interpretations(r, removed_claims)
    )
    if lost:
        findings.append("important_finding_lost")

    # questions: real, linked, specific
    for q in journey.questions:
        if (
            not q.text.rstrip().endswith("?")
            or not q.linked_item_ids
            or _GENERIC_QUESTION.match(q.text.strip())
        ):
            findings.append("question_not_specific")
            break

    # reassurance about nothing
    no_data = any(n.id == "gap_records" for n in journey.nodes)
    if no_data and int(journey.counts.get("no_material_concern", 0)) > 0:
        findings.append("false_reassurance")
    return GateResult(report=checked, findings=sorted(set(findings)), fixed=fixed)
