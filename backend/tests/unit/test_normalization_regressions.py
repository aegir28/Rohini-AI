"""Regression tests for the review blockers on the evidence layer: every typed field must come from what the
source says, and a negated or unsupported statement must never become a positive fact.

Each case is a sentence that once produced a wrong field. All text is invented."""

import json

import pytest

from app.agents.registry import SpecialtyRegistry
from app.docintel.contracts import (
    MAX_SNIPPET_CHARS,
    DocumentText,
    ExtractedFact,
    ExtractionBatch,
    PageText,
    verify_provenance,
)
from app.docintel.dates import parse_date
from app.docintel.normalize import (
    ImagingDetail,
    LabDetail,
    MedicationDetail,
    PathologyDetail,
    normalize_facts,
)
from app.orchestration.context import build_case_context
from tests.docs_support import make_pdf
from tests.medical_fixtures import INPUTS, fx, texts_for
from tests.orch_support import DOC8, drive, make_rig
from tests.specialist_support import relaxed_reading_policy, specialist_responder

pytestmark = pytest.mark.anyio


def only(
    category: str, text: str, **kw: str
) -> LabDetail | MedicationDetail | ImagingDetail | PathologyDetail:
    """The typed detail of one fact whose quote is exactly its text (so it passes provenance)."""
    fact = fx("t1", "doc_a", category, text)
    (done,) = normalize_facts([fact], texts_for([fact])).facts
    assert done.detail is not None
    return done.detail


def med(text: str) -> MedicationDetail:
    d = only("medication", text)
    assert isinstance(d, MedicationDetail)
    return d


def lab(text: str) -> LabDetail:
    d = only("lab_result", text)
    assert isinstance(d, LabDetail)
    return d


# ══ 1. compound units are kept whole or not at all ════════════════════════════════════════════════════
@pytest.mark.parametrize(
    ("text", "value", "unit"),
    [
        ("Creatinine 1.4 mg/dL", "1.4", "mg/dL"),
        ("Glucose 5.5 mmol/L", "5.5", "mmol/L"),
        ("Haemoglobin 12 g/dL", "12", "g/dL"),
        ("High sensitivity troponin 12 ng/L", "12", "ng/L"),
        ("TSH 2.1 mIU/L", "2.1", "mIU/L"),
        ("Cholesterol 190 mg/dl", "190", "mg/dl"),  # case is kept as written
        ("Potassium 4.1 mmol / L", "4.1", "mmol/L"),
        ("Oxygen 98 %", "98", "%"),
        ("Pressure 150 mmHg", "150", "mmHg"),
    ],
)
def test_a_lab_unit_is_kept_exactly_as_written(text: str, value: str, unit: str) -> None:
    d = lab(text)
    assert (d.value, d.unit) == (value, unit)


@pytest.mark.parametrize("text", ["Creatinine 1.4 mg/dL", "Glucose 5.5 mmol/L", "Haemoglobin 12 g/dL"])
def test_a_compound_unit_is_never_truncated_to_its_first_part(text: str) -> None:
    assert lab(text).unit not in {"mg", "mmol", "g"}


def test_a_compound_dose_unit_is_kept() -> None:
    d = med("Drug X 5 mg/5 mL syrup")
    assert (d.dose, d.unit) == ("5", "mg/5 mL")
    assert (med("Metformin 500 mg twice daily").dose, med("Metformin 500 mg twice daily").unit) == (
        "500",
        "mg",
    )


@pytest.mark.parametrize("text", ["Dose 5 mg/kg/day", "Level 12 widgets/L", "Count 3 cells/uL"])
def test_a_unit_that_is_not_fully_recognised_is_left_unset_not_cut(text: str) -> None:
    d = only("lab_result", text)
    assert isinstance(d, LabDetail) and d.unit is None


# ══ 2. lab flags come only from an explicit result marker ═════════════════════════════════════════════
@pytest.mark.parametrize(
    "text",
    [
        "High sensitivity troponin 12 ng/L",
        "LDL (low density lipoprotein) 3.2 mmol/L",
        "Low density lipoprotein 3.2 mmol/L",
        "hs-CRP 2 mg/L high-sensitivity assay",
        "Sodium 9 mmol/L (reference range: 4-5 mmol/L)",
        "Creatinine 1.4 mg/dL",
    ],
)
def test_a_word_in_the_test_name_or_description_is_not_a_flag(text: str) -> None:
    assert lab(text).flag is None


@pytest.mark.parametrize(
    ("text", "flag"),
    [
        ("HbA1c 8.2% high", "high"),
        ("HbA1c 8.2 % (ref 4.0-5.6 %) high", "high"),
        ("LDL 190 mg/dL H", "high"),
        ("Potassium 3.1 mmol/L L", "low"),
        ("Haemoglobin 10 g/dL decreased", "low"),
        ("Calcium 3.1 mmol/L critical", "critical"),
        ("Glucose 9 mmol/L abnormal", "abnormal"),
    ],
)
def test_an_explicit_result_marker_is_a_flag(text: str, flag: str) -> None:
    assert lab(text).flag == flag


# ══ 3. medicines: negation is preserved, never turned positive ════════════════════════════════════════
@pytest.mark.parametrize(
    "text",
    [
        "Aspirin 75 mg not taking",
        "Aspirin 75 mg was not discontinued",
        "Lisinopril 10 mg daily, current dose unknown",
        "Metformin 500 mg taking",  # a bare "taking" is not a statement of active use
        "Metformin 500 mg current",
        "Aspirin 75 mg not currently taking",
        "Aspirin 75 mg never taken",
    ],
)
def test_a_negated_or_unclear_status_is_never_recorded_as_active_or_stopped(text: str) -> None:
    assert med(text).status == "not_documented"


@pytest.mark.parametrize(
    "text", ["Aspirin 75 mg not taking", "Aspirin 75 mg was not discontinued", "Aspirin 75 mg never taken"]
)
def test_a_negated_status_is_flagged_as_uncertain(text: str) -> None:
    fact = fx("t1", "doc_a", "medication", text)
    (done,) = normalize_facts([fact], texts_for([fact])).facts
    assert any("not recorded as active or stopped" in u for u in done.uncertainty)


@pytest.mark.parametrize(
    ("text", "status"),
    [
        ("Metformin 500 mg, no longer taking", "stopped"),
        ("Aspirin 75 mg stopped 12 January 2026", "stopped"),
        ("Aspirin 75 mg, currently taking", "active"),
        ("Aspirin 75 mg ongoing", "active"),
        ("Aspirin 75 mg on hold", "held"),
    ],
)
def test_a_clear_status_statement_is_recorded(text: str, status: str) -> None:
    assert med(text).status == status


@pytest.mark.parametrize(
    "text",
    [
        "Metformin 500 mg twice daily after food for breakfast",
        "Warfarin 5 mg not for pregnancy",
        "Ibuprofen 400 mg do not use for pain",
        "Tablet X 10 mg for travel",
        "Amoxicillin 500 mg thrice daily for 7 days",  # a duration, not a purpose
    ],
)
def test_a_negated_or_non_clinical_for_phrase_is_not_an_indication(text: str) -> None:
    assert med(text).indication is None


def test_a_documented_purpose_is_still_recorded_and_a_duration_is_still_a_duration() -> None:
    assert med("Metformin 500 mg twice daily for type 2 diabetes").indication == "type 2 diabetes"
    assert med("Ramipril 5 mg indicated for hypertension").indication == "hypertension"
    assert med("Amoxicillin 500 mg thrice daily for 7 days").duration == "7 days"


@pytest.mark.parametrize(
    "text", ["Oral hypoglycemic agent", "Metformin, an oral agent", "Topical steroid class"]
)
def test_a_route_word_inside_a_drug_class_is_not_a_route(text: str) -> None:
    assert med(text).route is None


@pytest.mark.parametrize(
    ("text", "route"),
    [
        ("Metformin 500 mg twice daily orally", "oral"),
        ("Insulin 10 units SC", "subcutaneous"),
        ("Ceftriaxone 1 g IV", "intravenous"),
        ("Metformin oral tablet 500 mg", "oral"),
        ("Route: sublingual, Nitroglycerin 0.5 mg", "sublingual"),
    ],
)
def test_a_route_in_an_administration_context_is_recorded(text: str, route: str) -> None:
    assert med(text).route == route


# ══ 4. month names ════════════════════════════════════════════════════════════════════════════════════
@pytest.mark.parametrize(
    "text", ["Marketing 2020", "Decision 2021", "Mayo 2020", "Junction 2019", "Octopus 2022"]
)
def test_a_word_that_merely_starts_like_a_month_is_not_a_date(text: str) -> None:
    d = parse_date(text)
    assert (d.start, d.precision) == (None, "unknown") and d.text == text


@pytest.mark.parametrize(
    ("text", "start"),
    [
        ("March 2020", "2020-03-01"),
        ("Mar 2020", "2020-03-01"),
        ("September 2020", "2020-09-01"),
        ("Sep 2020", "2020-09-01"),
        ("Sept 2020", "2020-09-01"),
        ("12 Sept 2020", "2020-09-12"),
        ("May 2020", "2020-05-01"),
    ],
)
def test_real_month_names_and_standard_abbreviations_still_parse(text: str, start: str) -> None:
    assert parse_date(text).start == start


def test_a_medicine_start_that_is_not_a_real_date_is_not_recorded() -> None:
    assert med("Metformin 500 mg since Marketing 2020").start is None
    assert med("Metformin 500 mg since March 2020").start is not None


# ══ 5. provenance: the typed values must be inside the cited quote ════════════════════════════════════
PAGE = DocumentText(
    doc_id="d",
    pages=[
        PageText(
            page=1, text="Metformin 500 mg twice daily\nHbA1c 8.2 % on 12 March 2026", has_text_layer=True
        )
    ],
    extractor="t",
)


def verdict(**fields: object) -> str:
    raw: dict[str, object] = {
        "id": "x",
        "doc_id": "d",
        "category": "medication",
        "text": "Metformin 500 mg",
        "entities": [],
        "confidence": "high",
        "source": {"doc_id": "d", "page": 1, "snippet": "Metformin 500 mg twice daily"},
    } | fields
    batch = ExtractionBatch(doc_id="d", facts=[ExtractedFact.model_validate(raw)])
    return verify_provenance(batch, PAGE).verdicts["x"]


def test_the_review_example_is_rejected_not_verified() -> None:
    fact = fx(
        "m", "d", "medication", "Metformin 5000 mg daily", value="5000", date="2020", snippet="Metformin"
    )
    result = normalize_facts([fact], {"d": PAGE})
    assert result.facts == [] and result.rejected == {"m": "value_not_in_source"}


def test_a_fact_fully_supported_by_its_quote_is_verified() -> None:
    assert verdict() == "verified"
    assert verdict(value="500", unit="mg") == "verified"
    assert verdict(text="Metformin is 500 mg") == "verified"  # connectors may be added; no new content


@pytest.mark.parametrize(
    "change",
    [
        {"value": "5000"},  # wrong value
        {"value": "500", "unit": "g"},  # wrong unit
        {"date": "2020"},  # a date that is not in the quote
        {"text": "Metformin 1000 mg"},  # wrong dose in the text
        {"text": "Warfarin 500 mg"},  # wrong medication
        {"text": "Metformin 500 mg twice daily with food"},  # a claim beyond the quote ("food")
    ],
)
def test_a_value_unit_date_or_text_the_quote_does_not_contain_is_rejected(change: dict[str, str]) -> None:
    assert verdict(**change) == "value_not_in_source"


def test_a_date_is_verified_only_when_it_is_inside_the_quote() -> None:
    quote = {"doc_id": "d", "page": 1, "snippet": "HbA1c 8.2 % on 12 March 2026"}
    assert (
        verdict(category="lab_result", text="HbA1c", value="8.2", date="12 March 2026", source=quote)
        == "verified"
    )
    assert (
        verdict(category="lab_result", text="HbA1c", value="8.2", date="13 March 2026", source=quote)
        == "value_not_in_source"
    )
    only_value = {
        "doc_id": "d",
        "page": 1,
        "snippet": "HbA1c 8.2 %",
    }  # the date is on the page but not in the quote
    assert (
        verdict(category="lab_result", text="HbA1c", value="8.2", date="12 March 2026", source=only_value)
        == "value_not_in_source"
    )


def test_unsupported_facts_never_reach_the_case_or_the_evidence_index() -> None:
    bad = fx("b1", "doc_a", "medication", "Metformin 5000 mg daily", value="5000", snippet="Metformin")
    good = fx("g1", "doc_a", "symptom", "Cough")
    texts = {
        "doc_a": DocumentText(
            doc_id="doc_a",
            pages=[PageText(page=1, text="Metformin\nCough", has_text_layer=True)],
            extractor="t",
        )
    }
    ctx = build_case_context(INPUTS, [bad, good], [], 0, texts)
    assert ctx.unverified_facts_dropped == 1 and ctx.case.medications == []
    assert [f.fact_id for f in ctx.facts] == ["g1"] and [e.id for e in ctx.evidence_index] == ["ev_g1"]


# ══ 6. snippet size ═══════════════════════════════════════════════════════════════════════════════════
def snippet_of(length: int) -> tuple[ExtractedFact, DocumentText]:
    quote = ("Cough " + "a" * length)[:length]
    fact = fx("s", "d", "symptom", "Cough", snippet=quote)
    page = DocumentText(doc_id="d", pages=[PageText(page=1, text=quote, has_text_layer=True)], extractor="t")
    return fact, page


@pytest.mark.parametrize(
    ("length", "expected"), [(299, "verified"), (300, "verified"), (301, "snippet_too_long")]
)
def test_the_snippet_limit_boundary(length: int, expected: str) -> None:
    fact, page = snippet_of(length)
    assert MAX_SNIPPET_CHARS == 300
    assert verify_provenance(ExtractionBatch(doc_id="d", facts=[fact]), page).verdicts["s"] == expected


def test_a_whole_page_as_a_snippet_is_rejected_and_never_truncated() -> None:
    page_text = "\n".join(f"Line {i}: Cough and other findings recorded here." for i in range(12))
    fact = fx("w", "d", "symptom", "Cough", snippet=page_text)
    doc = DocumentText(
        doc_id="d", pages=[PageText(page=1, text=page_text, has_text_layer=True)], extractor="t"
    )
    assert len(page_text) > MAX_SNIPPET_CHARS
    result = normalize_facts([fact], {"d": doc})
    assert result.facts == [] and result.rejected == {"w": "snippet_too_long"}
    ctx = build_case_context(INPUTS, [fact], [], 0, {"d": doc})
    assert (
        ctx.facts == []
        and ctx.evidence_index == []
        and page_text not in json.dumps(ctx.model_dump(mode="json"))
    )


# ══ 7. imaging body region ════════════════════════════════════════════════════════════════════════════
def imaging(text: str) -> ImagingDetail:
    d = only("imaging_finding", text)
    assert isinstance(d, ImagingDetail)
    return d


@pytest.mark.parametrize(
    "text",
    [
        "CT scan for chest pain shows no mass",
        "MRI for back pain reported",
        "Ultrasound for abdominal discomfort shows nothing acute",
    ],
)
def test_the_reason_for_a_study_is_not_a_body_region(text: str) -> None:
    assert imaging(text).body_region is None


@pytest.mark.parametrize(
    ("text", "region"),
    [
        ("CT of chest shows no mass", "chest"),
        ("MRI of the lumbar spine shows a disc bulge", "lumbar spine"),
        ("Ultrasound of abdomen and pelvis shows fatty liver", "abdomen and pelvis"),
    ],
)
def test_a_region_stated_as_modality_of_region_is_recorded(text: str, region: str) -> None:
    assert imaging(text).body_region == region


# ══ 8. pathology specimen ═════════════════════════════════════════════════════════════════════════════
@pytest.mark.parametrize(
    "text",
    [
        "Biopsy from the patient was sent. Result: benign",
        "Biopsy of left breast was performed. Result: benign",
        "Sample from the colon was taken and showed polyps",
        "Specimen: tissue received and reviewed in the laboratory today by staff",
    ],
)
def test_a_phrase_with_a_verb_is_not_a_specimen(text: str) -> None:
    d = only("pathology_finding", text)
    assert isinstance(d, PathologyDetail) and d.specimen is None


@pytest.mark.parametrize(
    ("text", "specimen"),
    [
        ("Biopsy of left breast shows invasive ductal carcinoma", "left breast"),
        ("Specimen: colon polyp. Diagnosis: adenoma", "colon polyp"),
        ("Cytology sample from cervix shows no abnormality", "cervix"),
    ],
)
def test_a_short_noun_phrase_specimen_is_recorded(text: str, specimen: str) -> None:
    d = only("pathology_finding", text)
    assert isinstance(d, PathologyDetail) and d.specimen == specimen


# ══ 9. the extraction prompt is versioned, not edited in place ════════════════════════════════════════
def test_the_extraction_prompt_has_a_new_version_and_the_old_one_is_untouched() -> None:
    from app.orchestration.promptstore import load

    v1, v2 = load("fact_extraction", 1), load("fact_extraction", 2)
    assert v1.sha256 != v2.sha256 and v1.text in v2.text  # v2 only adds to v1
    assert "Categories:" not in v1.text and "300 characters" not in v1.text  # v1 is exactly as released
    assert "300 characters" in v2.text and "negated statement" in v2.text


async def test_the_pipeline_uses_the_new_prompt_and_drops_overlong_and_unsupported_facts() -> None:
    long_line = "Cough " + "b" * 400
    lines = ["Metformin 500 mg twice daily", "Chest tightness", long_line]
    facts = [
        {
            "category": "medication",
            "text": "Metformin",
            "value": "500",
            "unit": "mg",
            "confidence": "high",
            "page": 1,
            "snippet": lines[0],
        },
        {
            "category": "symptom",
            "text": "Chest tightness",
            "confidence": "high",
            "page": 1,
            "snippet": lines[1],
        },
        {
            "category": "symptom",
            "text": "Cough",
            "confidence": "high",
            "page": 1,
            "snippet": long_line,
        },  # too long
        {
            "category": "medication",
            "text": "Metformin",
            "value": "5000",
            "confidence": "high",
            "page": 1,
            "snippet": lines[0],
        },
    ]
    facts_json = json.dumps({"facts": facts})
    registry = SpecialtyRegistry.from_file()
    rig = await make_rig(
        responders={"FactsModelOutput": lambda request: facts_json} | specialist_responder(facts_json, DOC8),
        pdf=make_pdf(["\n".join(lines)]),
        registry=registry,
        enabled=tuple(registry.enabled_ids()),
        policy=relaxed_reading_policy(),
    )
    await drive(rig)
    request = next(r for r in rig.provider.requests if r.schema_name == "FactsModelOutput")
    assert "at most 300 characters" in request.messages[0].content
    stage = await rig.store.get_artifact(rig.run_id, "stage", "fact_extraction")
    # 2 dropped from the document; the scripted model also answers for the person's own description (a second page
    # to read) with the same four facts, and none of them can be quoted from it, so all four are dropped as well.
    assert stage is not None and stage.payload["counts"] == {
        "facts": 2,
        "dropped_unverified": 6,
        "extraction_cache_hits": 0,
    }
