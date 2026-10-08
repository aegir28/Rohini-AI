"""What each specialist concluded, in one of five outcomes.

The specialist contract (`specialist_report.v1`) is unchanged: this is a deterministic reading of what a specialist
returned, so the final report can count and show perspectives honestly instead of repeating them.

* unable_to_complete   the perspective did not run to a usable result (it failed, or it never returned).
* material_concern     it raised an interpretation it rated high, a contradiction, or a medicine concern about an
                       interaction, duplication or documented conflict. Every one of these carries evidence by contract.
* discussion_point     it raised something to talk about: an interpretation, a consideration, a lower-rated medicine
                       concern, a question for a doctor or a meaningful uncertainty.
* needs_information    it could not judge for lack of information (an `incomplete` report, or missing items listed)
                       and raised nothing else.
* no_material_concern  it had nothing to add. A perspective that only repeats what the record already says (patient
                       facts) has not raised a concern, so it counts here: repeating a record is not a finding.

A removed (unsupported) claim never counts, whatever the specialist said.
"""

from collections.abc import Collection, Iterable

from app.orchestration.journey_models import SpecialistOutcome
from app.schemas.specialist_report import Finding, SpecialistReport

_HIGH_CONCERN_KINDS = frozenset({"possible_interaction", "possible_duplication", "documented_conflict"})


def claim_id(report: SpecialistReport, finding: Finding) -> str:
    return f"cl_{report.specialist}_{finding.id}"


def kept_findings(report: SpecialistReport, removed: Collection[str]) -> list[Finding]:
    return [f for f in report.findings if claim_id(report, f) not in removed]


def interpretations(report: SpecialistReport, removed: Collection[str]) -> list[Finding]:
    """Findings and considerations that go beyond restating the record (and were not removed as unsupported)."""
    out = [f for f in kept_findings(report, removed) if f.kind != "patient_fact"]
    out += [f for f in report.considerations if claim_id(report, f) not in removed]
    return out


def medication_concerns(report: SpecialistReport) -> list[dict[str, object]]:
    review = (report.extensions or {}).get("medication_review") or {}
    return [c for c in review.get("concerns", []) if isinstance(c, dict)]


def classify(report: SpecialistReport, removed: Collection[str] = frozenset()) -> SpecialistOutcome:
    interp = interpretations(report, removed)
    concerns = medication_concerns(report)
    high_concern = [c for c in concerns if c.get("kind") in _HIGH_CONCERN_KINDS]
    review = (report.extensions or {}).get("medication_review") or {}
    points = [p for p in review.get("discussion_points", []) if isinstance(p, dict)]
    meaningful_unc = [u for u in report.uncertainties if u.impact in ("medium", "high")]
    base = {
        "specialist": report.specialist,
        "name": report.name,
        "interpretations": len(interp),
        "missing_items": len(report.missing_info),
        "questions": len(report.questions) + len(points),
        "concerns": len(concerns),
        "report_id": report.id,
    }
    if report.status == "failed":
        return SpecialistOutcome(outcome="unable_to_complete", **base)  # type: ignore[arg-type]
    if any(f.importance == "high" for f in interp) or high_concern or report.contradictions:
        outcome = "material_concern"
    elif interp or concerns or points or report.questions or meaningful_unc:
        outcome = "discussion_point"
    elif report.status == "incomplete" or report.missing_info:
        outcome = "needs_information"
    else:
        outcome = "no_material_concern"
    return SpecialistOutcome(outcome=outcome, **base)  # type: ignore[arg-type]


def classify_all(
    reports: Iterable[SpecialistReport],
    unavailable: Iterable[str],
    names: dict[str, str],
    removed: Collection[str] = frozenset(),
    *,
    data_available: bool = True,
) -> list[SpecialistOutcome]:
    """One outcome per perspective that was asked: those that returned, then those that could not be completed.

    With no readable information about the case at all, "nothing to raise" would only mean "nothing to look at", so
    those perspectives are counted as needing information instead (an absence of data is not an absence of concern)."""
    out = [classify(r, removed) for r in reports]
    if not data_available:
        out = [
            o.model_copy(update={"outcome": "needs_information"}) if o.outcome == "no_material_concern" else o
            for o in out
        ]
    for agent in unavailable:
        out.append(
            SpecialistOutcome(
                specialist=agent,
                name=names.get(agent) or agent.replace("_", " ").title(),
                outcome="unable_to_complete",
            )
        )
    return out
