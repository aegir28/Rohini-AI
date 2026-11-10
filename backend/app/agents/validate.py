"""Deterministic checks on a specialty agent's output. This is a CONTRACT check, not a medical one: it
verifies
that a report is internally consistent and that everything it cites exists in what the agent was given. It
cannot, and does not try to, judge whether the content is clinically right.

A report that fails is not shown; the caller turns it into an `incomplete`/`failed` outcome (never silent).
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from app.agents.contracts import AgentSpec, SpecialtyInput
from app.safety.output_lint import lint_document
from app.schemas.case import CaseV1
from app.schemas.medication_review import MedicationReview
from app.schemas.specialist_report import SpecialistReport

# Codes worth surfacing that do not make a report unusable.
WARNING_CODES = frozenset({"limitations_missing"})


@dataclass(frozen=True, slots=True)
class Violation:
    code: str
    ref: str = ""
    # A fix specific to this violation, built from the case's own record (never from the rejected
    # answer) and sent back to the model with the re-ask. Never logged: logs carry only the code
    # and the id-shaped ref.
    hint: str = ""

    @property
    def is_error(self) -> bool:
        return self.code not in WARNING_CODES

    def __str__(self) -> str:
        return f"{self.code}:{self.ref}" if self.ref else self.code


def case_fact_refs(case: CaseV1) -> set[str]:
    """Every `fact_ref` the structured case carries: the only fact ids an agent may cite."""
    return set(_ordered_fact_refs(case))


def allowed_references_text(case: CaseV1, source_ids: Sequence[str]) -> str:
    """The authoritative list of ids a specialist may reference, built from the SAME sets the validator checks
    (`case_fact_refs` and the retrieved source ids), so what the prompt allows and what validation accepts
    cannot drift apart. It also says what an id may be used for: a fact reference is not a question link."""
    facts = list(dict.fromkeys(_ordered_fact_refs(case)))
    sources = list(dict.fromkeys(source_ids))
    return "\n".join(
        [
            "FACT REFERENCES you may put in a finding's `fact_refs`. Copy each exactly, as a complete id "
            "with any prefix. A document id or a page number is NOT a fact reference:",
            ", ".join(facts) or "(none: this case has no record items, so cite no fact)",
            "",
            "SOURCE IDS you may put in `source_ids` or `evidence_refs[].source_id`:",
            ", ".join(sources) or "(none: no reference evidence was retrieved, so cite no source)",
            "",
            "QUESTION LINKS: `linked_to` of a question may hold ONLY ids YOU give to your own findings, "
            "considerations, uncertainties, missing_info or contradictions in this same answer. A fact "
            "reference is never a question link, and a question link is never a fact reference. `between` "
            "of a contradiction may hold your own ids or fact references from the list above.",
            "",
            "Every id you create (findings, considerations, uncertainties, missing_info, contradictions, "
            "questions) must be unique across the whole answer. A finding of kind patient_fact needs at "
            "least one fact reference; if it has none, it is an interpretation. Never invent, guess or reuse "
            "an id that is not listed here or created by you in this answer.",
        ]
    )


def _ordered_fact_refs(case: CaseV1) -> list[str]:
    inv = case.investigations
    groups = (
        case.symptoms,
        case.diagnoses,
        case.history,
        case.allergies,
        case.medications,
        case.procedures,
        case.surgeries,
        case.treatment_history,
        case.recommendations,
        inv.labs,
        inv.imaging,
        inv.ecg,
        inv.pathology,
    )
    return [item.fact_ref for group in groups for item in group]


_ID_SHAPE = re.compile(r"[A-Za-z0-9_.:-]{1,64}")

_CORRECTIONS: dict[str, str] = {
    "medication_review_invalid": "the medication_review does not match the required shape. Every medicine's "
    'purpose, dose, frequency and duration is an OBJECT {"status": "documented"|"not_documented"|'
    '"unclear", "value": "<text, only when documented>"}, never a plain string, a list or null; every '
    "concern has fact_refs and source_ids lists; limitations has at least one sentence",
    "medication_conflicts_record": "this medicine's purpose, dose, frequency or duration contradicts the "
    "record. Use status documented ONLY with a value written in the cited record item (copy it exactly), "
    "not_documented ONLY when the record does not state it, and unclear when it gives several values",
    "medication_not_reviewed": "a documented medicine has no entry in medication_review.medicines; add one "
    "for it",
    "medicine_fact_not_a_medication": "a medicine entry cites a fact that is not a medication; cite the "
    "listed medication fact",
    "unknown_fact_ref": "a fact reference not in the allowed list; use only listed ones, exactly as written",
    "patient_fact_untraced": "a patient_fact finding with no fact reference; add a listed one or make it an "
    "interpretation",
    "external_evidence_unsourced": "an external_evidence finding with no source id; add a listed source "
    "id or change its kind",
    "unknown_source": "a source id not in the allowed list; use only listed source ids",
    "duplicate_id": "an id used more than once; make every id unique",
    "contradiction_unknown_ref": "a contradiction `between` id that is neither yours nor a listed fact "
    "reference",
    "question_unlinked": "a question with an empty `linked_to`; link it to your own finding, uncertainty, "
    "missing_info or contradiction id",
    "question_unknown_ref": "a question link that is not the id of one of your own findings, considerations, "
    "uncertainties, missing_info or contradictions (a fact reference is not a valid link)",
    "confidence_unexplained": "an empty confidence reason; explain the confidence in a sentence",
    "status_note_missing": "a status other than complete without a status_note; add a short note",
    "unsafe_wording": "a sentence broke the output safety rule named in the reference (definitive_diagnosis: "
    "do not state a diagnosis as settled fact unless a record states it, say 'the records describe ...' or "
    "'this could be consistent with ...'; unsupported_certainty: no 'definitely', 'proves' or '100%'; "
    "medication_directive/prescribing: never tell the person to start, stop or change a medicine or give a "
    "dose; "
    "doctor_wrong/doctor_ranking: never say a doctor is wrong or rank opinions). Rewrite only the offending "
    "sentences; keep every id, reference and structure",
}


def correction_note(violations: Sequence[Violation]) -> str:
    """The text of a bounded re-ask: which rules the previous answer broke, by fixed code and (id-shaped) ref
    only, each with its fix. It carries no statements from the rejected answer."""
    lines = []
    for v in violations[:20]:
        ref = f" ({v.ref})" if v.ref and _ID_SHAPE.fullmatch(v.ref) else ""
        hint = f". {v.hint}" if v.hint else ""
        lines.append(f"- {v.code}{ref}: {_CORRECTIONS.get(v.code, 'fix this rule')}{hint}")
    return (
        "Your previous answer was rejected by an automatic check. Answer again, for the same perspective and "
        "the same case, using ONLY the allowed ids above. Do not change your role. Problems found:\n"
        + "\n".join(lines)
    )


def is_no_material_concern(report: SpecialistReport) -> bool:
    """A completed report with nothing to say: no findings, considerations or questions. That is how a
    perspective with no material, specialty-specific concern about a case answers (it still passes every
    validation rule). An incomplete report is not this: the case lacked what the perspective needed."""
    return (
        report.status == "complete"
        and not report.findings
        and not report.considerations
        and not report.questions
    )


def errors(violations: list[Violation]) -> list[Violation]:
    return [v for v in violations if v.is_error]


def validate_specialist_report(
    report: SpecialistReport, payload: SpecialtyInput, spec: AgentSpec
) -> list[Violation]:
    out: list[Violation] = []

    if report.specialist != spec.id:
        out.append(Violation("specialist_mismatch", report.specialist))
    if report.case_id != payload.case.case_id:
        out.append(Violation("case_mismatch"))
    if report.run_id != payload.run_id:
        out.append(Violation("run_mismatch"))
    if report.version != spec.version or report.tier != spec.tier:
        out.append(Violation("agent_metadata_mismatch"))

    facts = case_fact_refs(payload.case)
    source_ids = {s.id for s in payload.sources}

    findings = [*report.findings, *report.considerations]
    owned_ids = (
        [f.id for f in findings]
        + [u.id for u in report.uncertainties]
        + [m.id for m in report.missing_info]
        + [c.id for c in report.contradictions]
        + [q.id for q in report.questions]
    )
    seen: set[str] = set()
    for item_id in owned_ids:
        if item_id in seen:
            out.append(Violation("duplicate_id", item_id))
        seen.add(item_id)

    for finding in findings:
        for ref in finding.fact_refs:
            if ref not in facts:
                out.append(Violation("unknown_fact_ref", ref))
        if finding.kind == "patient_fact" and not finding.fact_refs:
            out.append(Violation("patient_fact_untraced", finding.id))
        if finding.kind == "external_evidence":
            if not finding.source_ids:
                out.append(Violation("external_evidence_unsourced", finding.id))
            for sid in finding.source_ids or []:
                if sid not in source_ids:
                    out.append(Violation("unknown_source", sid))

    for evidence in report.evidence_refs:
        if evidence.source_id not in source_ids:
            out.append(Violation("unknown_source", evidence.source_id))

    linkable = (
        {f.id for f in findings}
        | {u.id for u in report.uncertainties}
        | {m.id for m in report.missing_info}
        | {c.id for c in report.contradictions}
    )
    # A contradiction is between things in the record (fact ids) or between the agent's own statements.
    for contradiction in report.contradictions:
        for ref in contradiction.between:
            if ref not in linkable and ref not in facts:
                out.append(Violation("contradiction_unknown_ref", ref))
    for question in report.questions:
        if not question.linked_to:
            out.append(Violation("question_unlinked", question.id))
        for ref in question.linked_to:
            if ref not in linkable:
                out.append(Violation("question_unknown_ref", ref))

    if not report.limitations:
        out.append(Violation("limitations_missing"))
    if not report.confidence.reason.strip():
        out.append(Violation("confidence_unexplained"))
    if report.status != "complete" and not (report.status_note or "").strip():
        out.append(Violation("status_note_missing"))
    return out


def _name_key(name: str) -> str:
    return " ".join(name.lower().split())


def validate_medication_review(
    review: MedicationReview, case: CaseV1, source_ids: set[str]
) -> list[Violation]:
    """Contract + safety checks on a Medication Safety output. Deterministic; judges no medicine."""
    out: list[Violation] = []
    facts = case_fact_refs(case)
    med_fact_refs = {m.fact_ref for m in case.medications}
    medicine_ids = {m.id for m in review.medicines}
    concern_ids = {c.id for c in review.concerns}

    ids = (
        [m.id for m in review.medicines]
        + [c.id for c in review.concerns]
        + [d.id for d in review.discussion_points]
    )
    if len(set(ids)) != len(ids):
        out.append(Violation("duplicate_id"))
    reviewed = {ref for m in review.medicines for ref in m.fact_refs}
    # The same medicine and dose written twice (in a document and in the person's own description) is one
    # medicine: reviewing one entry covers its repeats. A different dose or medicine is not covered this way.
    by_ref = {
        m.fact_ref: (_name_key(m.name), (m.dose or "").replace(" ", "").lower()) for m in case.medications
    }
    reviewed_keys = {by_ref[ref] for ref in reviewed if ref in by_ref}
    reviewed_names = {name for name, _ in reviewed_keys}
    for ref in sorted(med_fact_refs - reviewed):
        name, dose = by_ref.get(ref, ("", ""))
        if (name, dose) in reviewed_keys or (not dose and name in reviewed_names):
            continue  # a repeat of a reviewed medicine, or the same medicine named without a dose
        out.append(Violation("medication_not_reviewed", ref))
    for medicine in review.medicines:
        for ref in medicine.fact_refs:
            if ref not in med_fact_refs:
                out.append(Violation("medicine_fact_not_a_medication", ref))
    for concern in review.concerns:
        for mid in concern.medication_ids:
            if mid not in medicine_ids:
                out.append(Violation("concern_unknown_medicine", mid))
        for ref in concern.fact_refs:
            if ref not in facts:
                out.append(Violation("unknown_fact_ref", ref))
        for sid in concern.source_ids:
            if sid not in source_ids:
                out.append(Violation("unknown_source", sid))
    for point in review.discussion_points:
        for ref in point.linked_to:
            if ref not in medicine_ids | concern_ids:
                out.append(Violation("discussion_unknown_ref", ref))
    for key, violation in lint_document(review.model_dump(mode="json")):
        out.append(Violation(f"unsafe_text:{violation.rule}", key))
    return out
