"""The adapter: pipeline artifacts in, the same case model (and the same rule findings) out."""

from pathlib import Path

from app.casemodel.adapter import sources
from app.casemodel.build import build_case
from app.casemodel.fixture import read_input
from app.casemodel.rules import run_rules
from app.docintel.contracts import DocumentText, PageText
from app.docintel.dates import parse_date
from app.docintel.normalize import ExtractionRecord, NormalizedFact
from app.orchestration.image_evidence import (
    ImageEvidence,
    ImageMarks,
    ImageObservation,
    ImageQualityAssessment,
)

ROOT = Path(__file__).resolve().parents[4] / "evals" / "casemodel"


def _pipeline_objects(case_id: str):  # type: ignore[no-untyped-def]
    data = read_input(ROOT / case_id / "input.json")
    texts = {
        d["doc_id"]: DocumentText(
            doc_id=d["doc_id"],
            pages=[PageText(page=i + 1, text=t, has_text_layer=True) for i, t in enumerate(d["pages"])],
            extractor="test",
        )
        for d in data["docs"]
        if d["pages"] and d["kind"] != "image"
    }
    texts["own_description"] = DocumentText(
        doc_id="own_description",
        pages=[PageText(page=1, text=data["own_text"], has_text_layer=True)],
        extractor="patient-description",
    )
    facts = [
        NormalizedFact(
            fact_id=f["fact_id"],
            doc_id=f["doc_id"],
            page=1,
            snippet=f["quote"],
            category=f["category"],
            label=f["label"],
            date=parse_date(f["date_iso"]),
            extraction=ExtractionRecord(
                method="static-fixture", extractor="test", provenance="verified", confidence="high"
            ),
            **{k: f[k] for k in ("value", "unit") if f[k] is not None},
        )
        for f in data["facts"]
    ]
    images = []
    for d in data["docs"]:
        if d["kind"] != "image":
            continue
        marks = (
            ImageMarks(name_present=True, name_initials="M", date_text="14-Sep-2026", views_visible=2)
            if d["doc_id"] == "img_xray_01"
            else None
        )
        images.append(
            ImageEvidence(
                image_id=d["label"],
                doc_id=d["doc_id"],
                mime_type="image/png",
                status="ok",
                image_type=d["image_type"],
                classification_confidence="high",
                quality=ImageQualityAssessment(rating="adequate", limitations=[]),
                observations=[
                    ImageObservation(id=f"obs{i}", text=t, confidence="high" if c >= 0.75 else "moderate")
                    for i, (t, c) in enumerate(d["observations"], start=1)
                ],
                limitations=[],
                dropped={},
                **({"marks": marks} if marks else {}),  # type: ignore[arg-type]
            )
        )
    types = {
        "note_01": "note",
        "xray_report_01": "imaging_report",
        "lab_cbc_01": "lab_report",
        "lab_bmp_01": "lab",
    }
    return data, facts, texts, types, images


def test_pipeline_objects_give_the_same_findings_as_the_fixture() -> None:
    data, facts, texts, types, images = _pipeline_objects("SEVO-SYN-ACC-001")
    docs, fin, own = sources(facts, texts, types, images)
    assert own.startswith("I am a 25-year-old")
    case = run_rules(build_case("c", docs, fin, own))
    fired = {d.rule_id for d in case.discrepancies} | {g.rule_id for g in case.gaps}
    assert {"R01", "R02", "R03", "R06"} <= fired
    img = [i for i in case.imaging if i.is_image]
    assert img and all(i.source == "ai_observed" for i in img)
    assert data["case_id"] == "SEVO-SYN-ACC-001"


def test_only_verified_facts_are_used_and_the_persons_words_stay_theirs() -> None:
    _data, facts, texts, types, images = _pipeline_objects("SEVO-SYN-ACC-001")
    unverified = facts[0].model_copy(
        update={
            "fact_id": "u1",
            "extraction": ExtractionRecord(
                method="static-fixture", extractor="test", provenance="snippet_not_found", confidence="low"
            ),
        }
    )
    _docs, fin, _own = sources([*facts, unverified], texts, types, images)
    assert "u1" not in {f.fact_id for f in fin}
    assert all(f.is_own for f in fin if f.doc_id == "own_description")


def test_one_pdf_holding_several_documents_is_read_as_separate_documents() -> None:
    """The fixture can be uploaded as a single multi-page PDF: a note, an X-ray report and a lab sheet."""
    pages = [
        "Orthopaedic Follow-up Note\nEncounter date: 11 Oct 2026\nCase history: motorcycle accident. Plan: review.",
        "Radiology Report\nRight index finger radiographs: AP/PA, oblique and lateral views\nFindings: fracture.",
        "Complete blood count\nHaemoglobin 14.6 g/dL (ref 13-17)\nGlucose 98 mg/dL",
    ]
    texts = {
        "d1": DocumentText(
            doc_id="d1",
            pages=[PageText(page=i + 1, text=t, has_text_layer=True) for i, t in enumerate(pages)],
            extractor="t",
        )
    }
    fact = NormalizedFact(
        fact_id="f1",
        doc_id="d1",
        page=3,
        snippet="Haemoglobin 14.6 g/dL (ref 13-17)",
        category="lab_result",
        label="Haemoglobin",
        date=parse_date("11 Oct 2026"),
        extraction=ExtractionRecord(
            method="static-fixture", extractor="t", provenance="verified", confidence="high"
        ),
        value="14.6",
        unit="g/dL",
    )
    docs, facts, _ = sources([fact], texts, {}, [])
    assert [d.kind for d in docs] == ["note", "imaging_report", "lab"]
    assert facts[0].doc_id == "d1~3" and facts[0].page == 1  # the fact follows its page
    case = run_rules(build_case("c", docs, facts, ""))
    assert case.observations[0].status == "normal"  # its printed range was found on the lab page


def test_a_single_kind_file_is_not_split() -> None:
    texts = {
        "d1": DocumentText(
            doc_id="d1",
            pages=[PageText(page=1, text="Haemoglobin 14.6 g/dL (ref 13-17)", has_text_layer=True)],
            extractor="t",
        )
    }
    docs, _, _ = sources([], texts, {}, [])
    assert [d.doc_id for d in docs] == ["d1"]
