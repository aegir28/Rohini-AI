"""SEVO-REG-MARK-001 and the review rules: marks are observations only; a reviewed PRINTED LINE may become the
person's own verified medication fact, a mark never can."""

from typing import Any

import pytest

from app.casemodel.build import FactIn, SourceDoc, build_case
from app.casemodel.entities import CaseModel
from app.docintel import evidence_review as er
from app.docintel.evidence import (
    AnnotationCandidate,
    EvidenceDimensions,
    EvidenceGeometry,
    PrescriptionEvidence,
    PrescriptionEvidencePage,
    PrintedOcrSpan,
)
from app.docintel.evidence_stage import EvidenceBundle
from app.docintel.mark_guard import ADHERENCE_WORDS, NOTE_TEXT, MarkNote, assert_inert, notes_for

DOC = "d0c00000-0000-4000-8000-000000000001"
LINE = "ocr_1_0"
LINE_TEXT = "Tab Amoxicillin 500 mg TDS x 5 days"


def bundle(mark_type: str = "strike_through", assigned: bool = True) -> EvidenceBundle:
    box = EvidenceGeometry(x=0.1, y=0.1, width=0.5, height=0.05)
    span = PrintedOcrSpan(id=LINE, page=1, text=LINE_TEXT, geometry=box, source_ref=f"document:{DOC}")
    extra: dict[str, Any] = {"medication_row_id": "row_x"} if assigned else {}
    mark = AnnotationCandidate(
        id="mark_1",
        page=1,
        annotation_type=mark_type,  # type: ignore[arg-type]
        geometry=box,
        detector="d",
        detector_version="v1",
        association_state="assigned" if assigned else "unassigned",
        **extra,
    )
    page = PrescriptionEvidencePage(
        page=1,
        dimensions=EvidenceDimensions(width=100, height=100),
        coordinate_system="normalized_0_1",
        printed_ocr=[span],
        annotations=[mark],
        source_image_ref=f"document:{DOC}",
    )
    ev = PrescriptionEvidence(
        schema_version="prescription-evidence.v1",
        document_id=DOC,
        source_document_ref=f"document:{DOC}",
        coordinate_system="normalized_0_1",
        pages=[page],
        generated_by="t",
    )
    return EvidenceBundle(document_id=DOC, state="ok", evidence=ev, image_width=100, image_height=100)


def facts() -> list[FactIn]:
    return [
        FactIn("f1", DOC, 1, LINE_TEXT, "medication", "Amoxicillin", "500", "mg"),
        FactIn("f2", DOC, 1, "Tab Pantoprazole 40 mg OD", "medication", "Pantoprazole", "40", "mg"),
    ]


def ev(
    kind: str, action: str, version: int = 1, corrected: dict[str, Any] | None = None, item: str | None = None
) -> er.Event:
    return er.Event(
        DOC, kind, item or ("mark_1" if kind == "mark" else LINE), version, action, corrected or {}
    )


# ── marks never change a medicine ───────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("action", ["confirm", "correct", "reject"])
@pytest.mark.parametrize("mark_type", ["strike_through", "cross", "circle", "underline", "tick_check"])
def test_reviewing_a_mark_never_changes_any_medication_fact(action: str, mark_type: str) -> None:
    before = facts()
    corrected = {"annotation_type": "circle"} if action == "correct" else {}
    after = er.apply_to_facts(before, [ev("mark", action, corrected=corrected)], {DOC: bundle(mark_type)})
    assert after == before, "a mark has no power over the Fact Ledger"


def test_the_case_built_with_or_without_a_strike_through_is_identical() -> None:
    docs = [SourceDoc(DOC, "prescription", [LINE_TEXT + "\nTab Pantoprazole 40 mg OD"])]
    plain = build_case("c", docs, facts())
    marked_facts = er.apply_to_facts(facts(), [ev("mark", "confirm")], {DOC: bundle("strike_through")})
    marked = build_case("c", docs, marked_facts)

    def keep(c: CaseModel) -> list[tuple[Any, ...]]:
        return [(m.name, m.dose, m.frequency, m.duration, m.end_date) for m in c.medications]

    assert keep(plain) == keep(marked) and len(plain.medications) == 2


def test_a_note_for_a_marked_line_is_neutral_and_carries_no_medicine() -> None:
    notes = notes_for(bundle("strike_through"))
    assert len(notes) == 1 and notes[0].text == NOTE_TEXT
    assert_inert(notes)
    assert not ADHERENCE_WORDS.search(NOTE_TEXT)
    assert "Amoxicillin" not in notes[0].model_dump_json()
    assert set(MarkNote.model_fields) == {"kind", "annotation_id", "page", "text"}, (
        "no medicine/dose field exists"
    )


def test_unassigned_or_unremarkable_marks_get_no_note() -> None:
    assert notes_for(bundle("strike_through", assigned=False)) == []
    assert notes_for(bundle("tick_check")) == []
    assert (
        notes_for(EvidenceBundle(document_id=DOC, state="unreadable", reason_code="image_not_readable")) == []
    )


@pytest.mark.parametrize(
    "text", ["You stopped taking it.", "The patient took the tablet.", "Skipped dose", "Medicine was changed"]
)
def test_a_note_that_claims_adherence_or_a_change_is_refused(text: str) -> None:
    with pytest.raises(ValueError):
        assert_inert([MarkNote(annotation_id="m", page=1, text=text)])


def test_a_mark_correction_can_only_retype_the_mark() -> None:
    assert er.MarkCorrection.model_validate({"annotation_type": "circle"})
    for bad in ({"medicine_name": "X"}, {"annotation_type": "circle", "frequency": "BD"}, {}):
        with pytest.raises(ValueError):
            er.MarkCorrection.model_validate(bad)


# ── printed lines: confirmed / corrected / rejected ─────────────────────────────────────────────────
def test_a_confirmed_line_changes_nothing() -> None:
    assert er.apply_to_facts(facts(), [ev("line", "confirm")], {DOC: bundle()}) == facts()


def test_a_rejected_line_leaves_the_report_but_other_medicines_stay() -> None:
    after = er.apply_to_facts(facts(), [ev("line", "reject")], {DOC: bundle()})
    assert [f.label for f in after] == ["Pantoprazole"]


def test_a_corrected_line_becomes_the_persons_own_verified_fact_and_recomputes_the_course() -> None:
    fix = {"medicine_name": "Amoxicillin", "strength": "250 mg", "frequency": "BD", "duration_days": 7}
    after = er.apply_to_facts(facts(), [ev("line", "correct", corrected=fix)], {DOC: bundle()})
    mine = next(f for f in after if f.fact_id.startswith("ur_"))
    assert (mine.label, mine.value, mine.unit, mine.confidence) == ("Amoxicillin", "250", "mg", 1.0)
    assert [f.label for f in after].count("Amoxicillin") == 1, "the old reading of that line is replaced"
    mine.start_iso = "2026-10-01"
    docs = [SourceDoc(DOC, "prescription", [LINE_TEXT])]
    med = next(m for m in build_case("c", docs, after).medications if m.name == "Amoxicillin")
    assert med.duration and "7" in med.duration, "the schedule is parsed by the same code as any other line"
    assert med.end_date == "2026-10-07", "the course end date is recomputed (day 1 + 6)"


@pytest.mark.parametrize(
    "bad",
    [{}, {"frequency": "take two now, then stop"}, {"duration_days": 0}, {"duration_days": 9999}, {"x": 1}],
)
def test_a_line_correction_accepts_typed_fields_only(bad: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        er.LineCorrection.model_validate(bad)


def test_the_newest_event_wins_and_the_original_is_never_overwritten() -> None:
    events = [ev("line", "confirm", 1), ev("line", "reject", 2), ev("line", "confirm", 3)]
    cur = er.latest(events)[(DOC, "line", LINE)]
    assert cur.version == 3 and er.status_of(cur) == "confirmed" and er.status_of(None) == "unreviewed"
