"""People never see internal ids or type codes, and the AI's observations read as short points."""

from pathlib import Path

from app.casemodel.fixture import case_from_input, read_input
from app.casemodel.names import plain_name, scrub, scrub_tree, short_points
from app.casemodel.report import build_report

ROOT = Path(__file__).resolve().parents[4] / "evals" / "casemodel"


def test_observations_become_short_points_without_joins() -> None:
    raw = [
        "Fracture line near the index finger.; Soft tissue swelling. ;Possible displacement; IMG-001: bone looks thin.",
        "Fracture line near the index finger.",
    ]
    points = short_points(raw)
    assert 2 <= len(points) <= 4
    assert not any(".;" in p or p.endswith((";", ".")) or "IMG-" in p for p in points)
    assert len(set(points)) == len(points)


def test_internal_ids_and_codes_are_scrubbed() -> None:
    assert "IMG-002" not in scrub("The image IMG-002 is dated 14 Sep.")
    assert "imaging_report" not in scrub("imaging_report has no name")
    assert scrub_tree({"id": "IMG-1", "text": {"en": "see IMG-3 now"}}) == {
        "id": "IMG-1",
        "text": {"en": "see now"},
    }


def test_the_acc_001_report_shows_no_internal_id_anywhere_a_person_reads() -> None:
    case, src = case_from_input(read_input(ROOT / "SEVO-SYN-ACC-001" / "input.json"))
    report = build_report(case, source_text=src)
    prose = repr(
        [report["bullets"], report["alerts"], report["cards"], report["visuals"], report["questions"]]
    )
    for bad in ("IMG-00", "imaging_report"):
        assert bad not in prose
    docs = {plain_name(d) for d in case.documents}
    assert all(n.startswith("your ") for n in docs)
