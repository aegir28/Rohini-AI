"""Evidence + medical data foundation: documents -> facts -> provenance -> timeline -> index -> specialist context.

Everything is deterministic and offline. The fixtures are invented (tests/medical_fixtures.py); no sentence in them
is medical content. The tests prove plumbing and honesty: every fact traces to a page, nothing is inferred or
invented, contradictions survive, and no identity reaches the structured context."""

import json
from pathlib import Path

import pytest

from app.agents.contracts import AgentSpec
from app.agents.registry import SpecialtyRegistry
from app.docintel.contracts import DocumentText, ExtractedFact, PageText
from app.docintel.dates import parse_date
from app.docintel.normalize import (
    ImagingDetail,
    LabDetail,
    MedicationDetail,
    NormalizedFact,
    PathologyDetail,
    normalize_facts,
)
from app.docintel.timeline import build_timeline
from app.docintel.validate import validate_upload
from app.evidence.index import EvidenceIndex, EvidenceQuery, StructuredEvidenceIndex
from app.orchestration.context import build_case_context
from app.orchestration.contracts import CaseContext, DocumentBrief
from app.orchestration.specialist_context import build_specialist_context, render_segments
from app.schemas.specialist_report import Finding
from tests.docs_support import make_pdf
from tests.medical_fixtures import (
    DATES,
    IMAGING_A,
    IMAGING_B,
    INPUTS,
    LABS_A,
    LABS_B,
    MEDS_A,
    MEDS_B,
    PATHOLOGY,
    fx,
    pages_for,
    texts_for,
)
from tests.orch_support import DOC8, drive, make_rig
from tests.specialist_support import relaxed_reading_policy, specialist_responder

pytestmark = pytest.mark.anyio

ALL = [*MEDS_A, *MEDS_B, *LABS_A, *LABS_B, *IMAGING_A, *IMAGING_B, *PATHOLOGY, *DATES]
SPECS = {s.id: s for s in SpecialtyRegistry.from_file().specs()}


def normalised(facts: list[ExtractedFact] | None = None) -> dict[str, NormalizedFact]:
    facts = facts or ALL
    result = normalize_facts(facts, texts_for(facts))
    return {f.fact_id: f for f in result.facts}


def med(fact_id: str) -> MedicationDetail:
    d = normalised()[fact_id].detail
    assert isinstance(d, MedicationDetail)
    return d


# ══ 1-3 documents: validation, duplicate detection, corrupt and unsupported files ════════════════════
async def test_a_normal_text_pdf_is_validated_with_type_size_pages_and_hash() -> None:
    data = make_pdf(["Creatinine 1.4 mg/dL", "Sodium 140 mmol/L"])
    result = await validate_upload(data, "application/pdf")
    assert (result.verdict, result.mime_type, result.pages) == ("ok", "application/pdf", 2)
    assert result.sha256 is not None and len(result.sha256) == 64 and result.size_bytes == len(data)


async def test_the_same_bytes_give_the_same_hash_so_a_duplicate_can_be_detected() -> None:
    data = make_pdf(["Creatinine 1.4 mg/dL"])
    first, second = (
        await validate_upload(data, "application/pdf"),
        await validate_upload(data, "application/pdf"),
    )
    other = await validate_upload(make_pdf(["Sodium 140 mmol/L"]), "application/pdf")
    assert first.sha256 == second.sha256 and first.sha256 != other.sha256


@pytest.mark.parametrize(
    ("data", "declared"),
    [
        (b"%PDF-1.4 this is cut off", "application/pdf"),  # corrupt PDF
        (b"MZ\x90\x00 not a document", "application/pdf"),  # an executable called a PDF
        (b"plain text", "text/plain"),  # unsupported type
        (b"", "application/pdf"),  # empty
    ],
)
async def test_a_corrupt_or_unsupported_document_is_rejected_with_a_fixed_note(
    data: bytes, declared: str
) -> None:
    result = await validate_upload(data, declared)
    assert result.verdict == "rejected" and result.note
    assert "MZ" not in result.note and "plain" not in result.note  # the note never echoes file content


# ══ dates: exactly as written, never guessed ══════════════════════════════════════════════════════════
@pytest.mark.parametrize(
    ("text", "start", "end", "precision", "uncertain"),
    [
        ("2026-04-12", "2026-04-12", "2026-04-12", "day", False),
        ("12 April 2026", "2026-04-12", "2026-04-12", "day", False),
        ("April 2026", "2026-04-01", "2026-04-30", "month", False),
        ("2019", "2019-01-01", "2019-12-31", "year", False),
        ("about 2019", "2019-01-01", "2019-12-31", "year", True),
        ("10 Jan 2026 to 14 Jan 2026", "2026-01-10", "2026-01-14", "range", False),
        ("25/04/2026", "2026-04-25", "2026-04-25", "day", False),  # only day-first is possible
        ("05/04/2026", None, None, "unknown", False),  # day-first or month-first: not guessed
        ("31 February 2026", None, None, "unknown", False),  # not a real date
        ("last winter", None, None, "unknown", False),
    ],
)
def test_dates_keep_their_precision_and_are_never_guessed(
    text: str, start: str | None, end: str | None, precision: str, uncertain: bool
) -> None:
    d = parse_date(text)
    assert (d.start, d.end, d.precision, d.uncertain) == (start, end, precision, uncertain)
    assert d.text == text  # the wording is always kept


def test_a_missing_date_stays_missing() -> None:
    d = parse_date(None)
    assert (d.text, d.start, d.precision, d.known) == (None, None, "unknown", False)


# ══ 4, 11, 12 medicines ═══════════════════════════════════════════════════════════════════════════════
def test_a_medicine_keeps_every_documented_field_and_only_those() -> None:
    m = med("m1")
    assert (m.name, m.dose, m.unit, m.route, m.frequency) == ("Metformin", "500", "mg", "oral", "twice daily")
    assert m.indication == "type 2 diabetes" and m.start is not None and m.start.precision == "month"
    assert m.stop is None and m.duration is None and m.status == "not_documented"


def test_multiple_medicines_are_each_kept_with_their_own_fields() -> None:
    assert med("m2").frequency == "at night" and med("m2").dose == "20"
    stop = med("m3").stop
    assert stop is not None and (med("m3").status, stop.start) == ("stopped", "2026-01-12")
    assert med("m4").frequency == "once daily"
    assert (med("m5").name, med("m5").dose, med("m5").frequency) == ("Ramipril", None, None)


def test_a_purpose_is_never_inferred() -> None:
    for fact_id in ("m2", "m3", "m4", "m5"):  # these facts do not state why the medicine is taken
        assert med(fact_id).indication is None
        assert "documented purpose" in normalised()[fact_id].missing
    assert "documented purpose" not in normalised()["m1"].missing  # it is written there


def test_missing_medicine_details_are_reported_as_missing_not_filled() -> None:
    assert {"dose", "frequency", "route"} <= set(normalised()["m5"].missing)


def test_contradictory_medicine_records_are_both_kept_and_linked() -> None:
    result = normalize_facts(ALL, texts_for(ALL))
    metformin = next(c for c in result.conflicts if c.kind == "medication" and c.subject == "metformin")
    assert set(metformin.fact_ids) == {"m1", "m6"} and metformin.fields == ["dose"]
    aspirin = next(c for c in result.conflicts if c.kind == "medication" and c.subject == "aspirin")
    assert set(aspirin.fact_ids) == {"m3", "m7"} and aspirin.fields == ["status"]
    by_id = {f.fact_id: f for f in result.facts}
    assert {"m1", "m6", "m3", "m7"} <= by_id.keys()  # nothing was merged or dropped
    assert metformin.id in by_id["m1"].conflicts and metformin.id in by_id["m6"].conflicts
    assert "Both are kept" in metformin.description


def test_a_dose_change_on_different_dates_is_not_called_a_contradiction() -> None:
    facts = [
        fx("a", "doc_a", "medication", "Metformin 500 mg twice daily, started January 2024"),
        fx("b", "doc_b", "medication", "Metformin 1000 mg twice daily, started June 2025"),
    ]
    assert normalize_facts(facts, texts_for(facts)).conflicts == []  # undated start text is not a fact date


# ══ 5-7 labs, imaging, pathology ══════════════════════════════════════════════════════════════════════
def test_a_lab_result_has_test_value_unit_range_flag_and_date() -> None:
    d = normalised()["l1"].detail
    assert isinstance(d, LabDetail)
    assert (d.test, d.value, d.unit, d.reference_range, d.flag) == ("HbA1c", "8.2", "%", "4.0-5.6 %", "high")
    assert d.collected is not None and d.collected.start == "2026-04-12"


def test_an_abnormal_flag_is_not_worked_out_from_a_value_and_a_range() -> None:
    d = normalised()["l3"].detail  # 9 against 4-5 looks high, but the document never says so
    assert isinstance(d, LabDetail) and d.flag is None and d.reference_range is not None
    assert (normalised()["l2"].detail.flag, normalised()["l2"].detail.reference_range) == (None, None)  # type: ignore[union-attr]
    assert "reference range" in normalised()["l2"].missing


def test_an_imaging_report_has_modality_region_date_finding_and_impression() -> None:
    d = normalised()["i1"].detail
    assert isinstance(d, ImagingDetail)
    assert (d.modality, d.body_region, d.impression) == ("MRI", "lumbar spine", "mild protrusion")
    assert d.study_date is not None and d.study_date.precision == "month" and "L4-L5" in d.finding


def test_a_pathology_report_has_specimen_finding_diagnosis_and_date() -> None:
    d = normalised()["p1"].detail
    assert isinstance(d, PathologyDetail)
    assert (d.specimen, d.diagnosis) == ("left breast", "invasive ductal carcinoma")
    assert d.date is not None and d.date.start == "2026-02-05"


def test_conflicting_reports_are_preserved_for_labs_imaging_and_pathology() -> None:
    result = normalize_facts(ALL, texts_for(ALL))
    kinds = {(c.kind, frozenset(c.fact_ids)) for c in result.conflicts}
    assert ("lab", frozenset({"l1", "l4"})) in kinds
    assert ("imaging", frozenset({"i1", "i2"})) in kinds
    both = [
        fx(
            "q1",
            "doc_a",
            "pathology_finding",
            "Biopsy of left breast. Diagnosis: benign",
            date="5 February 2026",
        ),
        fx(
            "q2",
            "doc_b",
            "pathology_finding",
            "Biopsy of left breast. Diagnosis: malignant",
            date="5 February 2026",
        ),
    ]
    assert {c.kind for c in normalize_facts(both, texts_for(both)).conflicts} == {"pathology"}
    by_id = {f.fact_id for f in result.facts}
    assert {"l1", "l4", "i1", "i2"} <= by_id  # both sides of every conflict are still there


# ══ 13 provenance ═════════════════════════════════════════════════════════════════════════════════════
def test_every_normalised_fact_traces_to_document_page_snippet_and_extraction_record() -> None:
    texts = texts_for(ALL)
    result = normalize_facts(ALL, texts)
    assert len(result.facts) == len(ALL) and result.rejected == {}
    for f in result.facts:
        assert f.extraction.provenance == "verified" and f.verified
        page = texts[f.doc_id].page_text(f.page)
        assert page is not None and f.snippet.casefold() in page.casefold()
        assert (f.extraction.method, f.extraction.extractor) == ("model_extraction", "static-fixture")


def test_a_fact_whose_quote_is_not_on_its_page_is_rejected_not_normalised() -> None:
    invented = fx("x1", "doc_a", "diagnosis", "Heart failure", snippet="Heart failure, severe")
    good = fx("x2", "doc_a", "symptom", "Cough")
    texts = {
        "doc_a": DocumentText(
            doc_id="doc_a", pages=[PageText(page=1, text="Cough", has_text_layer=True)], extractor="t"
        )
    }
    result = normalize_facts([invented, good], texts)
    assert [f.fact_id for f in result.facts] == ["x2"] and result.rejected == {"x1": "snippet_not_found"}
    wrong_page = fx("x3", "doc_a", "symptom", "Cough", page=2)
    assert normalize_facts([wrong_page], texts).rejected == {"x3": "page_missing"}
    assert normalize_facts([good], {}).rejected == {"x2": "page_missing"}  # no text for that document at all


def test_facts_without_page_text_are_kept_only_as_unchecked_never_verified() -> None:
    result = normalize_facts([fx("u1", "doc_a", "symptom", "Cough")])
    (only,) = result.facts
    assert only.extraction.provenance == "unchecked" and not only.verified
    assert StructuredEvidenceIndex(result.facts).run(EvidenceQuery()).facts == []  # not verified evidence
    shown = StructuredEvidenceIndex(result.facts).run(EvidenceQuery(verified_only=False))
    assert [f.fact_id for f in shown.facts] == ["u1"]


def test_uncertainty_and_suspected_wording_are_preserved() -> None:
    n = normalised()
    assert n["d7"].certainty == "suspected" and any("suspected" in u for u in n["d7"].uncertainty)
    assert any("approximate" in u for u in n["d3"].uncertainty)
    assert any("without guessing" in u for u in n["d6"].uncertainty)
    low = normalize_facts([fx("c1", "doc_a", "symptom", "Cough", confidence="low")], None).facts[0]
    assert "low extraction confidence" in low.uncertainty


# ══ 9, 10, 14 timeline ════════════════════════════════════════════════════════════════════════════════
def test_the_timeline_is_chronological_and_never_places_an_undated_fact() -> None:
    result = normalize_facts(ALL, texts_for(ALL))
    t = build_timeline(result.facts, result.conflicts)
    starts = [e.date.start or "" for e in t.events]
    assert starts == sorted(starts) and all(starts)
    undated = {fid for e in t.undated for fid in e.fact_ids}
    assert "d5" in undated and "d6" in undated
    assert not undated & {fid for e in t.events for fid in e.fact_ids}


def test_ranges_months_and_approximate_dates_keep_their_span_and_are_marked_uncertain() -> None:
    t = build_timeline(list(normalised(DATES).values()))
    by = {e.fact_ids[0]: e for e in t.events}
    assert (by["d4"].date.start, by["d4"].date.end, by["d4"].date.precision) == (
        "2026-01-10",
        "2026-01-14",
        "range",
    )
    assert by["d3"].date.uncertain and by["d3"].uncertain
    assert by["d4"].uncertain  # not an exact day
    assert not by["d8"].uncertain  # an exact day


def test_contradictory_dates_for_one_event_are_both_kept_and_flagged() -> None:
    result = normalize_facts(ALL, texts_for(ALL))
    t = build_timeline(result.facts, result.conflicts)
    surgery = [e for e in t.events if e.category == "surgery"]
    assert {e.date.start for e in surgery} == {"2019-01-01", "2020-01-01"}
    assert all(e.uncertain and e.conflicts for e in surgery)
    assert any(c.kind == "date" and set(c.fact_ids) == {"d1", "d2"} for c in result.conflicts)


def test_events_on_the_same_day_are_grouped_and_every_event_traces_to_facts() -> None:
    result = normalize_facts(ALL, texts_for(ALL))
    t = build_timeline(result.facts, result.conflicts)
    same_day = [e for e in t.events if e.group == "day_2026-02-03"]
    assert {e.fact_ids[0] for e in same_day} == {"d7", "d8"}
    known = {f.fact_id for f in result.facts}
    assert all(set(e.fact_ids) <= known and e.fact_ids for e in [*t.events, *t.undated])
    assert len(t.events) + len(t.undated) == len(result.facts)  # one event per fact: nothing merged or lost


def test_the_timeline_is_deterministic() -> None:
    result = normalize_facts(ALL, texts_for(ALL))
    assert build_timeline(result.facts, result.conflicts) == build_timeline(
        list(reversed(result.facts)), result.conflicts
    )


# ══ 15 evidence retrieval ═════════════════════════════════════════════════════════════════════════════
def index() -> StructuredEvidenceIndex:
    result = normalize_facts(ALL, texts_for(ALL))
    return StructuredEvidenceIndex(result.facts, result.conflicts)


def ids(result: object) -> set[str]:
    return {f.fact_id for f in result.facts}  # type: ignore[attr-defined]


def test_the_index_answers_the_named_questions() -> None:
    ix = index()
    assert ids(ix.medications()) == {"m1", "m2", "m3", "m4", "m5", "m6", "m7"}
    assert ids(ix.labs()) == {"l1", "l2", "l3", "l4"}
    assert ids(ix.imaging()) == {"i1", "i2"} and ids(ix.pathology()) == {"p1"}
    assert ids(ix.facet("procedures")) == {"d1", "d2"}


def test_the_index_filters_by_document_term_and_date_and_reports_pages() -> None:
    ix = index()
    only_b = ix.run(EvidenceQuery(doc_ids=["doc_b"], categories=["lab_result"]))
    assert ids(only_b) == {"l4"} and [(p.doc_id, p.page, p.fact_ids) for p in only_b.pages] == [
        ("doc_b", 1, ["l4"])
    ]
    assert ids(ix.run(EvidenceQuery(terms=["hba1c"]))) == {"l1", "l4"}
    assert ids(ix.run(EvidenceQuery(terms=["hba1c", "high"]))) == {"l1"}  # every term must appear
    april = ix.run(EvidenceQuery(date_from="2026-03-01", date_to="2026-04-30", include_undated=False))
    assert ids(april) >= {"l1", "l2", "l3", "l4", "i1", "i2"} and "d5" not in ids(april)
    assert "d5" in ids(ix.run(EvidenceQuery(date_from="2026-03-01", date_to="2026-04-30")))  # undated kept


def test_the_index_truncates_and_says_so() -> None:
    result = index().run(EvidenceQuery(limit=3))
    assert len(result.facts) == 3 and result.truncated


async def test_the_index_satisfies_the_async_interface_a_semantic_index_will_also_implement() -> None:
    ix: EvidenceIndex = index()
    result = await ix.query(EvidenceQuery(categories=["lab_result"]))
    assert ids(result) == {"l1", "l2", "l3", "l4"}


def test_the_index_traces_a_fact_to_document_page_and_quote_and_scopes_timeline_and_conflicts() -> None:
    ix = index()
    assert ix.trace("l1") == ("doc_a", 1, "HbA1c 8.2 % (ref 4.0-5.6 %) high on 12 April 2026")
    assert ix.trace("nope") is None
    assert {e.fact_ids[0] for e in ix.timeline_events(["l1", "d5"])} == {"l1", "d5"}
    assert {c.kind for c in ix.conflicts_for(["l1"])} == {"lab"}


# ══ 16 specialist context ═════════════════════════════════════════════════════════════════════════════
def case_context(facts: list[ExtractedFact] | None = None) -> CaseContext:
    facts = facts or ALL
    briefs = [DocumentBrief(doc_id=d, type="lab", pages=1, text_layer="full") for d in ("doc_a", "doc_b")]
    return build_case_context(INPUTS, facts, briefs, 1, texts_for(facts))


def spec_with(sections: list[str]) -> AgentSpec:
    # not general_medicine: the baseline perspective is shown every conflict (see test_the_baseline_...)
    return SPECS["diabetology"].model_copy(update={"context_requirements": sections})


def test_the_case_context_carries_structured_facts_timeline_conflicts_uncertainty_and_gaps() -> None:
    ctx = case_context()
    assert len(ctx.facts) == len(ALL) and ctx.unverified_facts_dropped == 0
    assert all(f.verified for f in ctx.facts)
    assert [m.route for m in ctx.case.medications if m.fact_ref == "m1"] == ["oral"]
    assert ctx.case.investigations.pathology and ctx.case.surgeries  # the new sections are filled
    assert {c.kind for c in ctx.conflicts} >= {"medication", "lab", "imaging", "date"}
    assert ctx.timeline_detail.undated and ctx.uncertainties
    items = " ".join(m.item for m in ctx.case.missing_information)
    assert "could not be read" in items and "Dates for" in items and "documented purpose" in items


def test_a_specialist_gets_the_complete_case_with_derived_material_scoped_to_its_sections() -> None:
    ctx = case_context()
    sc = build_specialist_context(ctx, spec_with(["labs", "imaging"]))
    assert sc.case == ctx.case  # nothing is filtered out of the patient's record
    assert sc.priority_sections == ["labs", "imaging", "medications"]  # medicines are always relevant
    assert {"l1", "i1", "m1"} <= set(sc.priority_fact_ids) and "d5" not in sc.priority_fact_ids
    assert {e.fact_ids[0] for e in [*sc.timeline, *sc.undated]} == set(sc.priority_fact_ids)
    assert all(set(c.fact_ids) & set(sc.priority_fact_ids) for c in sc.conflicts)
    assert {e for e in sc.evidence_ids} == {e.id for e in ctx.evidence_index}  # every citable id, always


def test_the_baseline_perspective_is_shown_every_conflict_but_a_specialty_only_those_in_its_sections() -> (
    None
):
    ctx = case_context()
    sections = ["labs"]
    narrow = build_specialist_context(ctx, spec_with(sections))
    baseline = build_specialist_context(
        ctx, SPECS["general_medicine"].model_copy(update={"context_requirements": sections})
    )
    assert {c.id for c in baseline.conflicts} == {c.id for c in ctx.conflicts}
    assert {c.id for c in narrow.conflicts} < {c.id for c in ctx.conflicts}  # scoped, as before


def test_a_section_the_specialty_needs_but_the_record_lacks_is_reported_missing_not_filled() -> None:
    facts = [*MEDS_A, *LABS_A]
    sc = build_specialist_context(case_context(facts), spec_with(["labs", "pathology", "ecg"]))
    assert sc.missing_sections == ["pathology", "ecg"]
    assert any("No pathology found" in m.item for m in sc.missing_information)


def test_a_specialty_that_names_no_sections_looks_at_everything() -> None:
    ctx = case_context()
    sc = build_specialist_context(ctx, spec_with([]))
    assert set(sc.priority_fact_ids) == {f.fact_id for f in ctx.facts}


def test_the_prompt_blocks_cite_fact_ids_keep_conflicts_and_never_include_page_text() -> None:
    ctx = case_context()
    blocks = dict(render_segments(build_specialist_context(ctx, spec_with(["labs", "imaging"]))))
    timeline = blocks["TIMELINE (oldest first; dates exactly as documented)"]
    assert "HbA1c" in timeline and "facts l1" in timeline and "[month]" in timeline
    conflicts = blocks["CONFLICTING RECORDS (both sides kept; do not choose one)"]
    assert "[lab]" in conflicts and "neither has been chosen" in conflicts.lower()
    page_filler = "FULL PAGE FILLER THAT NO FACT QUOTES"
    texts = {d: pages_for(d, ALL, [page_filler]) for d in ("doc_a", "doc_b")}
    leaked = build_case_context(INPUTS, ALL, [], 0, texts)
    assert page_filler not in json.dumps(leaked.model_dump(mode="json"))  # only quoted snippets travel


def test_an_older_stored_context_without_the_evidence_layer_still_loads() -> None:
    data = case_context().model_dump(mode="json", exclude_none=True)
    for key in ("facts", "timeline_detail", "conflicts", "uncertainties", "unverified_facts_dropped"):
        data.pop(key)
    old = CaseContext.model_validate(data)
    assert old.facts == [] and old.timeline_detail.events == []
    assert build_specialist_context(old, spec_with(["labs"])).priority_sections  # still usable


# ══ 17 identity and PII ═══════════════════════════════════════════════════════════════════════════════
IDENTITY = ["rahul.sharma@example.com", "9876543210", "Rahul Sharma", "UHID 556677"]


def test_identity_in_a_document_never_reaches_the_structured_context_or_the_prompt_blocks() -> None:
    facts = [
        fx(
            "n1",
            "doc_a",
            "medication",
            "Metformin 500 mg twice daily. Patient name: Rahul Sharma. UHID 556677",
        ),
        fx("n2", "doc_a", "symptom", "Cough. Contact 9876543210 or rahul.sharma@example.com"),
        fx("n3", "doc_a", "lab_result", "HbA1c 8.2 % high. Patient name: Rahul Sharma", date="12 April 2026"),
    ]
    ctx = case_context(facts)
    sc = build_specialist_context(ctx, spec_with(["labs"]))
    everything = json.dumps(
        {
            "case": ctx.case.model_dump(mode="json"),
            "facts": [f.model_dump(mode="json") for f in ctx.facts],
            "timeline": ctx.timeline_detail.model_dump(mode="json"),
            "conflicts": [c.model_dump(mode="json") for c in ctx.conflicts],
            "blocks": render_segments(sc),
        }
    )
    for secret in IDENTITY:
        assert secret not in everything, secret
    assert len(ctx.facts) == 3 and all(f.verified for f in ctx.facts)  # cleaned, and still traceable


def test_the_structured_models_have_no_identity_fields() -> None:
    forbidden = {"name", "patient_name", "email", "phone", "dob", "owner_label", "display_name", "address"}
    for model in (NormalizedFact, ImagingDetail, LabDetail, PathologyDetail):
        assert not forbidden & set(model.model_fields), model
    assert "name" in MedicationDetail.model_fields  # a medicine's name is clinical content, not identity


# ══ no inference, no invention ════════════════════════════════════════════════════════════════════════
def test_nothing_is_created_that_the_document_does_not_state() -> None:
    f = normalised([fx("z1", "doc_a", "medication", "Ramipril")])["z1"]
    d = f.detail
    assert isinstance(d, MedicationDetail)
    assert all(
        v is None for v in (d.dose, d.unit, d.route, d.frequency, d.duration, d.start, d.stop, d.indication)
    )
    assert d.status == "not_documented" and f.date.precision == "unknown" and f.date.start is None
    ctx = case_context([fx("z1", "doc_a", "medication", "Ramipril")])
    (m,) = ctx.case.medications
    assert (m.dose, m.freq, m.route, m.indication, m.status, m.start) == (None,) * 6


def test_every_fact_in_the_case_is_in_the_evidence_index_and_nothing_else_is() -> None:
    ctx = case_context()
    from_case = {
        i.fact_ref
        for section in (
            ctx.case.symptoms,
            ctx.case.diagnoses,
            ctx.case.history,
            ctx.case.allergies,
            ctx.case.medications,
            ctx.case.procedures,
            ctx.case.surgeries,
            ctx.case.treatment_history,
            ctx.case.recommendations,
            ctx.case.investigations.labs,
            ctx.case.investigations.imaging,
            ctx.case.investigations.ecg,
            ctx.case.investigations.pathology,
        )
        for i in section
    }
    assert (
        from_case == {e.id.removeprefix("ev_") for e in ctx.evidence_index} == {f.fact_id for f in ctx.facts}
    )


def test_unverified_facts_are_left_out_of_the_case_and_counted() -> None:
    bad = fx("b1", "doc_a", "diagnosis", "Heart failure", snippet="Heart failure, severe")
    facts = [*MEDS_A[:1], bad]
    texts = {"doc_a": pages_for("doc_a", MEDS_A[:1])}
    ctx = build_case_context(INPUTS, facts, [], 0, texts)
    assert ctx.unverified_facts_dropped == 1 and ctx.case.diagnoses == []
    assert "b1" not in {e.id.removeprefix("ev_") for e in ctx.evidence_index}


# ══ 9 contract: a finding can cite fact, evidence, document and page ══════════════════════════════════
def test_a_finding_cites_facts_that_resolve_to_document_page_and_quote() -> None:
    finding = Finding(
        id="fd1",
        statement="HbA1c 8.2 % is documented.",
        kind="patient_fact",
        importance="high",
        fact_refs=["l1"],
    )
    ix = index()
    ((doc, page, quote),) = [ix.trace(r) for r in finding.fact_refs]  # type: ignore[misc]
    assert (doc, page) == ("doc_a", 1) and "8.2" in quote
    assert {f"ev_{r}" for r in finding.fact_refs} <= {
        f"ev_{f.fact_id}" for f in index().run(EvidenceQuery()).facts
    }


# ══ end to end through the real stages with the offline provider ══════════════════════════════════════
async def test_the_whole_pipeline_builds_the_evidence_layer_and_gives_specialists_structured_blocks() -> None:
    lines = [
        "Metformin 500 mg twice daily orally for type 2 diabetes",
        "Metformin 1000 mg twice daily",
        "HbA1c 8.2 % high",
        "Appendectomy",
        "Chest tightness",
    ]
    cats = ["medication", "medication", "lab_result", "surgery", "symptom"]
    dates = [None, None, "12 April 2026", "2019", None]
    quotes = [
        f"{t} on {d}" if d else t for t, d in zip(lines, dates, strict=True)
    ]  # a date is inside its quote
    lines = quotes
    facts = [
        {"category": c, "text": t, "confidence": "high", "page": 1, "snippet": q} | ({"date": d} if d else {})
        for c, t, q, d in zip(cats, [x.split(" on ")[0] for x in quotes], quotes, dates, strict=True)
    ]
    facts.append(  # not on the page: must be dropped, never reach a specialist
        {
            "category": "diagnosis",
            "text": "Heart failure",
            "confidence": "high",
            "page": 1,
            "snippet": "Heart failure",
        }
    )
    facts_json = json.dumps({"facts": facts})
    registry = SpecialtyRegistry.from_file()
    rig = await make_rig(
        responders={"FactsModelOutput": lambda request: facts_json} | specialist_responder(facts_json, DOC8),
        pdf=make_pdf(["\n".join(lines)]),
        registry=registry,
        enabled=tuple(registry.enabled_ids()),
        policy=relaxed_reading_policy(),
    )
    result = await drive(rig)
    assert result["case_structuring"] == "ok" and result["finish"] in ("complete", "partial")
    art = await rig.store.get_artifact(rig.run_id, "case_context")
    assert art is not None
    ctx = CaseContext.model_validate(art.payload)
    assert len(ctx.facts) == 5 and all(f.verified for f in ctx.facts)
    assert "Heart failure" not in json.dumps(
        ctx.model_dump(mode="json")
    )  # the untraceable fact never arrived
    assert {c.kind for c in ctx.conflicts} == {"medication"} and ctx.timeline_detail.undated
    sent = [
        m.content
        for r in rig.provider.requests
        if r.schema_name == "SpecialistModelOutput"
        for m in r.messages
    ]
    assert sent, "a specialist was called"
    blob = "\n".join(sent)
    for heading in (
        "TIMELINE",
        "UNCERTAINTIES",
        "CONFLICTING RECORDS",
        "MISSING INFORMATION",
        "EVIDENCE INDEX",
    ):
        assert heading in blob
    # structured blocks, never the raw PDF (the draft knowledge-pack lines, ids "kp-...", are background text, not record text)
    record_only = "\n".join(ln for ln in blob.splitlines() if not ln.startswith("kp-"))
    assert "%PDF" not in blob and "Heart failure" not in record_only
    # the specialists' findings cite fact ids that resolve to a document page
    stored = await rig.store.list_artifacts(rig.run_id, "specialist")
    ix = StructuredEvidenceIndex(ctx.facts, ctx.conflicts)
    cited = {
        ref
        for a in stored
        if a.payload.get("report")
        for finding in a.payload["report"]["findings"]
        for ref in finding["fact_refs"]
    }
    assert cited and all(ix.trace(ref) is not None for ref in cited)


def test_no_secret_or_provider_name_is_in_the_new_modules() -> None:
    root = Path(__file__).resolve().parents[2] / "app"
    text = "\n".join(
        (root / p).read_text()
        for p in (
            "docintel/dates.py",
            "docintel/normalize.py",
            "docintel/timeline.py",
            "evidence/index.py",
            "orchestration/specialist_context.py",
        )
    ).lower()
    for word in ("openai", "anthropic", "gemini", "api_key", "apikey", "secret", "bearer"):
        assert word not in text, word
