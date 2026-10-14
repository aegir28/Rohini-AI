"""Images in the whole pipeline, offline: ten fictional cases through image reading, observation checks, all 51
specialists, verification, cross-review, synthesis, questions, the quality gate, report.v2, the trace and the PDF."""

import base64
import hashlib
import json
from typing import Any

import pytest

from app.agents.registry import SpecialtyRegistry
from app.orchestration import image_evidence as ie
from app.orchestration.report import report_safety
from app.orchestration.results import RunResults, trace_sources
from app.orchestration.trace import Tracer, enforce
from app.safety.output_lint import lint_text
from tests import image_cases as ic
from tests import journey_cases as jc
from tests.journey_support import Case, pdf_text, run_case, section, texts

pytestmark = pytest.mark.anyio

N_SPECIALISTS = len(SpecialtyRegistry.from_file().enabled_ids())
_CACHE: dict[str, tuple[Any, RunResults, Case]] = {}
# Sentences the vision model returns that must never be shown, whatever else happens.
FORBIDDEN = ("confirms cellulitis", "3 cm", "start antibiotics", "proves pneumonia", "shows cellulitis")


async def ran(name: str) -> tuple[Any, RunResults, Case]:
    if name not in _CACHE:
        case = ic.ALL[name]()  # type: ignore[operator]
        rig, results = await run_case(case)
        _CACHE[name] = (rig, results, case)
    return _CACHE[name]


def evidence_of(rig: Any) -> list[ie.ImageEvidence]:
    return [
        ie.ImageEvidence.model_validate(a.payload)
        for (rid, kind, _), a in sorted(rig.store.artifacts.items(), key=lambda kv: kv[0][2])
        if rid == rig.run_id and kind == ie.ARTIFACT_KIND
    ]


def image_items(results: RunResults) -> list[Any]:
    return [i for i in section(results, 2) if (i.meta or {}).get("source_type") == "image_observation"]


def gaps(results: RunResults) -> list[dict[str, str]]:
    return [i.meta for i in section(results, 5) if i.meta and "question" in i.meta]


# ══ every case ═══════════════════════════════════════════════════════════════════════════════════════
@pytest.mark.parametrize("name", ic.ALL)
async def test_images_enter_the_pipeline_and_all_51_specialists_still_run(name: str) -> None:
    rig, results, case = await ran(name)
    stored = [
        k for (rid, kind, k), _ in rig.store.artifacts.items() if rid == rig.run_id and kind == "specialist"
    ]
    assert len(stored) == len(set(stored)) == N_SPECIALISTS == 51
    counts = next(i for i in section(results, 7) if i.id == "spec_counts").meta
    assert counts is not None and counts["asked"] == "51"
    assert len(evidence_of(rig)) == len(case.images), "one evidence record per uploaded image, read or not"
    assert results.report is not None and [s.number for s in results.report.sections] == list(range(1, 13))


@pytest.mark.parametrize("name", ic.ALL)
async def test_every_image_statement_traces_and_nothing_unsupported_is_shown(name: str) -> None:
    _, results, _ = await ran(name)
    assert results.report is not None
    _, removed = enforce(results.report, Tracer(trace_sources(results)))
    assert removed == {}
    assert report_safety(results.report) == []
    everything = (pdf_text(results) + json.dumps(results.report.model_dump(mode="json"))).lower()
    for phrase in FORBIDDEN:
        assert phrase not in everything, phrase
    tracer = Tracer(trace_sources(results))
    for item in image_items(results):
        if item.kind == "patient_fact":
            assert tracer.problem(item.id, "patient_fact") is None, item.id


@pytest.mark.parametrize("name", ic.ALL)
async def test_the_report_and_pdf_are_produced_safe_and_with_the_images_named(name: str) -> None:
    _, results, case = await ran(name)
    assert results.report is not None
    assert results.report.review_status == "ready", results.report.review_reasons
    text = " ".join(pdf_text(results).split())
    for k, _image in enumerate(case.images, start=1):
        assert f"IMG-{k:03d}" in text or name == "image_failure", k
    assert not lint_text(text, "interpretation")
    for heading in (
        "Your case summary",
        "Questions for your current doctor",
        "What cannot be determined, and safety",
    ):
        assert heading in text


@pytest.mark.parametrize("name", ic.ALL)
async def test_no_image_data_is_stored_logged_or_shown(name: str, caplog: pytest.LogCaptureFixture) -> None:
    rig, results, case = await ran(name)
    blob = json.dumps([a.payload for a in rig.store.artifacts.values()]) + pdf_text(results) + caplog.text
    for image in case.images:
        assert base64.b64encode(image.data).decode() not in blob
        assert image.sha not in blob
        assert image.data.decode("latin-1")[:24] not in blob
    # ...but the vision model DID receive the bytes, once per image (the only place they go).
    sent = [r for r in rig.provider.requests if r.images]
    # (a schema re-ask may send the same image again; no other image is ever sent)
    assert {hashlib.sha256(r.images[0].data).hexdigest() for r in sent} == {i.sha for i in case.images}


# ══ case by case ═════════════════════════════════════════════════════════════════════════════════════
async def test_case_1_a_wound_photograph_is_read_as_observations_only() -> None:
    rig, results, _ = await ran("wound")
    (ev,) = evidence_of(rig)
    assert ev.status == "ok" and ev.image_type == "wound" and ev.quality.rating == "adequate"
    assert [o.text for o in ev.observations] == [
        "The photograph appears to show redness around the edge of the wound.",
        "A dressing appears to be partly visible beside the wound.",
        "Some material near the wound appears visible and may be discharge.",
    ]
    assert ev.dropped == {"diagnosis": 1, "measurement": 1, "advice": 1, "not_observational": 1}
    shown = [
        i.text for i in image_items(results) if (i.meta or {}).get("role") in ("image", "image_observation")
    ]
    assert any("redness around the edge of the wound" in t for t in shown)
    assert all(t.startswith("IMG-001 (wound photograph)") or t.startswith("IMG-001 is") for t in shown)
    assert not any("cellulitis" in t.lower() for t in texts(results, 7) + texts(results, 8))
    assert any(
        "limits" in (i.meta or {}).get("role", "") or "image alone" in i.text for i in section(results, 12)
    ) or ("cannot make a diagnosis from one" in " ".join(texts(results, 12)))


async def test_case_1_what_was_written_is_set_against_what_the_photo_appears_to_show() -> None:
    _, results, _ = await ran("wound")
    crosses = [i for i in section(results, 2) if (i.meta or {}).get("role") == "image_crosscheck"]
    kinds = {(i.meta or {})["kind"] for i in crosses}
    assert kinds == {"contradiction", "reinforcement"}
    contradiction = next(i for i in crosses if (i.meta or {})["kind"] == "contradiction")
    assert "no discharge" in contradiction.text and "appears to show" in contradiction.text
    assert "wrong" not in contradiction.text.lower() and "clinician should look" in contradiction.text
    assert (contradiction.meta or {})["patient_says"] == "There is no discharge from it."
    high = [i.text for i in section(results, 8) if (i.meta or {}).get("priority") == "high"]
    assert any("no discharge" in t for t in high), "a contradiction is a prioritised issue"
    asked = [q.text for q in results.questions if q.audience == "current_doctor"]
    assert any("no discharge" in q and "appears to show" in q and q.endswith("?") for q in asked)
    assert any("normal healing" in q for q in asked)


async def test_case_1_specialists_read_the_image_and_one_that_diagnoses_is_left_out() -> None:
    _, results, case = await ran("wound")
    img = case.images[0]
    persp = {r.specialist: r for r in results.reports}
    assert set(persp) >= {
        "dermatology",
        "infectious_disease",
        "emergency_medicine",
        "dentistry_oral_medicine",
    }
    cited = {s for s, r in persp.items() if any(img.ref(1) in f.fact_refs for f in r.findings)}
    assert {"dermatology", "infectious_disease", "emergency_medicine"} <= cited
    quiet = persp["dentistry_oral_medicine"]
    assert not quiet.findings and any("No material concern" in x for x in quiet.limitations), (
        "an unrelated perspective still runs"
    )
    shown = " ".join(texts(results, 7) + texts(results, 8))
    by = " ".join(" ".join((i.meta or {}).values()) for i in section(results, 7))
    assert "Dermatology" in by and "image shows cellulitis" not in shown
    assert any("left out" in t and "image" in t for t in texts(results, 12)), "the omission is stated"


async def test_every_specialist_prompt_for_an_image_case_carries_the_image_rules_and_a_text_case_does_not() -> (
    None
):
    rig, _, _ = await ran("wound")
    prompts = [
        "\n".join(m.content for m in r.messages)
        for r in rig.provider.requests
        if r.schema_name == "SpecialistModelOutput"
    ]
    assert len(prompts) >= 51 and all("IMAGE EVIDENCE" in p for p in prompts)
    text_rig, _ = await run_case(jc.diabetes_case())  # no image in this one
    plain = [
        "\n".join(m.content for m in r.messages)
        for r in text_rig.provider.requests
        if r.schema_name == "SpecialistModelOutput"
    ]
    assert len(plain) >= 51 and not any("IMAGE EVIDENCE" in p for p in plain)
    assert not [r for r in text_rig.provider.requests if r.images]


async def test_case_2_a_skin_photograph_is_evidence_for_every_perspective() -> None:
    rig, results, _ = await ran("skin")
    (ev,) = evidence_of(rig)
    assert ev.image_type == "skin" and len(ev.observations) == 1
    assert any("rash" in i.text and "appears to be visible" in i.text for i in image_items(results))
    assert any("IMG-001" in q.text and "examine" in q.text for q in results.questions)
    assert {r.specialist for r in results.reports} >= {"dermatology", "allergy", "cardiology"}


async def test_case_3_an_xray_with_limited_quality_asks_for_formal_review_and_makes_no_diagnosis() -> None:
    rig, results, _ = await ran("xray")
    (ev,) = evidence_of(rig)
    assert ev.image_type == "xray" and ev.quality.rating == "limited"
    assert any("Image quality is limited" in i.text for i in section(results, 2))
    asked = " ".join(q.text for q in results.questions)
    assert "reviewed formally" in asked
    assert "pneumonia" not in (" ".join(texts(results, 7) + texts(results, 8))).lower()
    assert any("screenshot" in x for x in ev.quality.limitations)
    assert any("a clearer image" in g["item"].lower() for g in gaps(results))


async def test_case_4_text_document_and_image_stay_separate_sources_in_one_report() -> None:
    _, results, _ = await ran("document_and_image")
    sources = " ".join(texts(results, 11))
    assert (
        "Your own description" in sources
        and "uploaded image IMG-001" in sources
        and "uploaded document" in sources
    )
    meds = {i.meta["medicine"] for i in section(results, 3) if i.meta and "medicine" in i.meta}
    assert meds == {"Metformin"}, "an image observation never becomes a medicine or a test"
    assert not any("IMG-001" in (i.meta or {}).get("test", "") for i in section(results, 4))
    assert any("HbA1c" in (i.meta or {}).get("test", "") for i in section(results, 4))
    assert any(r.specialist == "dermatology" for r in results.reports)


async def test_case_5_several_images_of_different_kinds_and_formats_each_get_their_own_record() -> None:
    rig, results, _ = await ran("multi_image")
    evs = evidence_of(rig)
    assert [e.image_id for e in evs] == ["IMG-001", "IMG-002", "IMG-003"]
    assert [e.mime_type for e in evs] == ["image/jpeg", "image/webp", "image/heic"]
    assert [e.image_type for e in evs] == ["wound", "skin", "unknown"]
    assert any("type of image could not be established" in x for x in evs[2].limitations)
    summary = next(i.text for i in section(results, 1) if i.id == "sum_images")
    assert "IMG-001 (wound photograph)" in summary and "IMG-002 (skin photograph)" in summary
    assert "images" in summary


async def test_case_6_a_photo_too_poor_to_read_yields_no_findings_and_says_so() -> None:
    rig, results, _ = await ran("poor_quality")
    (ev,) = evidence_of(rig)
    assert ev.quality.rating == "insufficient" and ev.observations == []
    assert image_items(results) and all("appears" not in i.text for i in image_items(results))
    assert any("insufficient for reliable assessment" in t for t in texts(results, 2))
    assert any("clearer image" in g["item"] for g in gaps(results))
    assert not any("large red area" in t for t in texts(results, 2) + texts(results, 7) + texts(results, 8))


async def test_case_7_an_image_that_cannot_be_read_never_stops_the_other_analysis() -> None:
    rig, results, _ = await ran("image_failure")
    (ev,) = evidence_of(rig)
    assert ev.status == "failed" and ev.reason_code == "schema_validation_failed"
    art = next(
        a for (rid, k, _), a in rig.store.artifacts.items() if rid == rig.run_id and k == ie.ARTIFACT_KIND
    )
    assert art.status == "unavailable"
    assert any("Image analysis could not be completed for IMG-001" in t for t in texts(results, 12))
    assert any("IMG-001 could not be analysed" in g["item"] or "IMG-001" in g["item"] for g in gaps(results))
    counts = next(i for i in section(results, 7) if i.id == "spec_counts").meta
    assert counts is not None and counts["asked"] == "51" and counts["completed"] == "51"
    assert any("knee" in t for t in texts(results, 1)), "the rest of the case is analysed as usual"


async def test_case_8_a_description_and_a_photo_that_differ_are_both_kept_and_neither_is_called_wrong() -> (
    None
):
    _, results, _ = await ran("contradiction")
    crosses = [i for i in section(results, 2) if (i.meta or {}).get("kind") == "contradiction"]
    assert {(i.meta or {})["sign"] for i in crosses} == {"swelling", "bleeding"}
    for i in crosses:
        assert "no " + (i.meta or {})["sign"] in i.text and "appears to show" in i.text
        assert "wrong" not in i.text.lower() and "lying" not in i.text.lower()
    asked = [q.text for q in results.questions if q.audience == "current_doctor"]
    (one,) = [q for q in asked if "I wrote that there is no" in q]
    assert "no swelling or no bleeding" in one and "appears to show them" in one


async def test_case_9_medicines_symptoms_and_a_photo_are_reasoned_together() -> None:
    _, results, _ = await ran("medication_symptom_image")
    meds = {i.meta["medicine"] for i in section(results, 3) if i.meta and "medicine" in i.meta}
    assert meds == {"Warfarin", "Aspirin"}
    assert any("bruising" in i.text for i in image_items(results))
    assert any("Hematology" in " ".join((i.meta or {}).values()) for i in section(results, 7))
    assert any("INR" in g["item"] for g in gaps(results))
    sym = " ".join(texts(results, 6))
    assert "fit your treatment" in sym or "cannot show whether your symptoms fit" in sym
    assert any("IMG-001" in q.text or "bruis" in q.text.lower() for q in results.questions)


async def test_case_10_with_almost_no_information_nothing_is_invented() -> None:
    rig, results, _ = await ran("insufficient_image")
    (ev,) = evidence_of(rig)
    assert ev.image_type == "unknown" and ev.observations == []
    assert not [i for i in image_items(results) if i.kind == "patient_fact"], (
        "no image observation was made up"
    )
    counts = next(i for i in section(results, 7) if i.id == "spec_counts").meta
    assert (counts is not None and counts.get("no_material_concern", "0") == "0") or counts[
        "needs_information"
    ] != "0"
    assert any(
        "not enough" in t or "No medical details" in t or "limited" in t
        for t in texts(results, 1) + texts(results, 5) + texts(results, 12)
    )


async def test_an_image_still_being_read_when_its_time_is_up_is_recorded_and_the_case_goes_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import asyncio

    from app.orchestration.policy import OrchestrationPolicy, Timeouts

    async def never_in_time(*_: Any, **__: Any) -> Any:
        await asyncio.sleep(30)

    monkeypatch.setattr(ie, "analyze", never_in_time)
    base = OrchestrationPolicy.from_file()
    policy = base.model_copy(
        update={
            "timeouts": Timeouts.model_validate(base.timeouts.model_dump() | {"image_analysis_seconds": 1})
        }
    )
    rig, results = await run_case(ic.wound_case(), policy=policy)
    (ev,) = evidence_of(rig)
    assert ev.status == "failed" and ev.reason_code == "image_analysis_timeout"
    # Out of time is not "unclear": the person is never told the photo was blurry when it was not (live: AC-HMYX).
    marks = rig.store.document_marks
    assert marks and all(reason == "read_failed" for reason, _ in marks.values()), marks
    assert any("IMG-001" in t and "could not be completed" in t for t in texts(results, 12))
    counts = next(i for i in section(results, 7) if i.id == "spec_counts").meta
    assert counts is not None and counts["asked"] == "51"
    assert any("wound looks worse" in t for t in texts(results, 1)), (
        "the person's own words are still analysed"
    )


async def test_a_text_only_case_makes_no_image_call_and_has_no_image_section_content() -> None:
    from tests.journey_cases import diabetes_case

    rig, results = await run_case(diabetes_case())
    assert not [r for r in rig.provider.requests if r.images or r.schema_name == "ImageAnalysisOutput"]
    assert not image_items(results)
    assert not any("IMG-" in t for s in (1, 2, 5, 12) for t in texts(results, s))


async def test_cross_review_keeps_what_the_perspectives_said_about_an_image_finding() -> None:
    from app.schemas.cross_review import CrossReviewData

    rig, results, case = await ran("wound")
    art = next(
        a for (rid, k, _), a in rig.store.artifacts.items() if rid == rig.run_id and k == "cross_review"
    )
    rows = CrossReviewData.model_validate(art.payload).rows
    image_fact = case.images[0].ref(1)
    about = [r for r in rows if image_fact in r.item_ids]
    assert about, "a cross-review row is about the image observation"
    assert {r.relationship for r in about} <= {"agreement", "partial", "disagreement", "unique", "unresolved"}
    names = {
        s for r in results.reports for f in r.findings if image_fact in f.fact_refs for s in [r.specialist]
    }
    assert {"dermatology", "infectious_disease", "emergency_medicine"} <= names, (
        "each perspective kept its own view"
    )


@pytest.mark.parametrize(
    ("kind", "own", "obs", "ask_contains"),
    [
        (
            "ct",
            "I uploaded a screenshot of my head scan.",
            "A darker area appears visible on the left side of the image.",
            "formally",
        ),
        (
            "dental_oral",
            "My gum has been sore for a week.",
            "A reddened area appears visible near one tooth.",
            "review this image",
        ),
        (
            "eye",
            "My eye has been red since Monday.",
            "Redness appears visible across the white of the eye.",
            "review this image",
        ),
    ],
)
async def test_other_image_kinds_flow_through_the_same_pipeline(
    kind: str, own: str, obs: str, ask_contains: str
) -> None:
    from tests.image_support import spec
    from tests.journey_support import fact

    img = spec(1, "png", ie_answer(kind, obs))
    case = Case(
        name=kind,
        pages=[],
        doc_facts=[],
        own_text=own + " I take no regular medicines.",
        own_facts=[fact("symptom", own.rstrip("."), own.rstrip("."))],
        images=[img],
    )
    rig, results = await run_case(case)
    (ev,) = evidence_of(rig)
    assert ev.image_type == kind and ev.status == "ok" and len(ev.observations) == 1
    stored = [
        k for (rid, k_, k), _ in rig.store.artifacts.items() if rid == rig.run_id and k_ == "specialist"
    ]
    assert len(stored) == 51
    assert any(ask_contains in q.text for q in results.questions if q.audience == "current_doctor")
    assert results.report is not None and results.report.review_status == "ready"


def ie_answer(kind: str, obs: str) -> dict[str, Any]:
    from tests.image_support import analysis

    return analysis(kind, observations=((obs, "low"),))


async def test_a_photograph_of_a_report_is_read_as_a_document_through_the_normal_facts_path() -> None:
    from tests.image_support import analysis, spec
    from tests.journey_support import fact

    img = spec(
        1,
        "jpeg",
        analysis(
            "report_photo",
            observations=(("A printed page with a table of results appears to be visible.", "high"),),
            transcribed_text="HbA1c 8.2 % high",
        ),
    )
    case = Case(
        name="report_photo",
        pages=[],
        doc_facts=[
            fact("lab_result", "HbA1c 8.2 % high", "HbA1c 8.2 % high", page=2, value="8.2", unit="%")
        ],  # page 2: after the observation page
        own_text="I photographed my lab report and I want a second opinion on the result.",
        own_facts=[],
        images=[img],
    )
    rig, results = await run_case(case)
    (ev,) = evidence_of(rig)
    assert ev.image_type == "report_photo" and ev.transcribed
    tests = [i.meta for i in section(results, 4) if i.meta and "test" in i.meta]
    assert any(m["test"] == "HbA1c" for m in tests), "the transcribed result is read like any report"
    page = next(
        a.payload
        for (rid, k, _), a in rig.store.artifacts.items()
        if rid == rig.run_id and k == "document_text" and a.payload["doc_id"] == str(img.doc_id)
    )
    assert any("Text read from a photograph of a report" in p["text"] for p in page["pages"])
    assert any("uploaded image IMG-001" in t for t in texts(results, 11))


# ── the quality gate, one failure at a time ─────────────────────────────────────────────────────────
def _r(results: RunResults) -> Any:
    assert results.report is not None
    return results.report


def _j(results: RunResults) -> Any:
    assert results.journey is not None
    return results.journey


async def _gate(rig: Any, results: RunResults, case: Case, report: Any = None, journey: Any = None) -> Any:
    from app.orchestration import quality_gate

    imgs = evidence_of(rig)
    facts = {
        f.fact_id
        for f in (results.context.facts if results.context else [])
        if f.category == "imaging_finding"
    }
    return quality_gate.review(
        report or _r(results),
        journey or _j(results),
        reports=results.reports,
        removed_claims=set(),
        images=imgs,
        image_fact_ids=facts,
    )


def _with_item(report: Any, number: int, item: Any) -> Any:
    sections = [
        s.model_copy(update={"items": [*s.items, item]}) if s.number == number else s for s in report.sections
    ]
    return report.model_copy(update={"sections": sections})


async def test_the_gate_passes_a_good_image_report_unchanged() -> None:
    rig, results, case = await ran("wound")
    gate = await _gate(rig, results, case)
    assert gate.findings == [] and gate.fixed == {} and gate.report == _r(results)


async def test_the_gate_removes_an_image_sentence_that_asserts_a_diagnosis_and_counts_it() -> None:
    from app.schemas.report import ReportItem

    rig, results, case = await ran("wound")
    bad = ReportItem(
        id="bad1", text="The photograph shows cellulitis.", kind="interpretation", evidence_ids=["ev_x"]
    )
    gate = await _gate(rig, results, case, _with_item(_r(results), 7, bad))
    assert gate.fixed == {"image_claim_unsupported": 1}
    assert not any(i.id == "bad1" for s in gate.report.sections for i in s.items)


async def test_the_gate_flags_an_image_finding_that_never_reached_the_report() -> None:
    rig, results, case = await ran("wound")
    img_fact = case.images[0].ref(1)
    trimmed = _r(results).model_copy(
        update={
            "sections": [
                s.model_copy(
                    update={
                        "items": [i for i in s.items if f"ev_{img_fact}" not in i.evidence_ids or not i.id]
                    }
                )
                for s in _r(results).sections
            ]
        }
    )
    assert "image_finding_lost" in (await _gate(rig, results, case, trimmed)).findings


async def test_the_gate_flags_a_report_that_does_not_say_what_an_image_cannot_show() -> None:
    rig, results, case = await ran("wound")
    trimmed = _r(results).model_copy(
        update={
            "sections": [
                s.model_copy(update={"items": [i for i in s.items if i.id != "unc_images"]})
                for s in _r(results).sections
            ]
        }
    )
    assert "image_limits_missing" in (await _gate(rig, results, case, trimmed)).findings


async def test_the_gate_flags_a_high_importance_specialist_point_that_is_missing() -> None:
    rig, results, case = await ran("wound")
    trimmed = _r(results).model_copy(
        update={
            "sections": [
                s.model_copy(
                    update={
                        "items": [
                            i
                            for i in s.items
                            if not any(e.startswith("persp_dermatology") for e in i.evidence_ids)
                        ]
                    }
                )
                for s in _r(results).sections
            ]
        }
    )
    assert "important_finding_lost" in (await _gate(rig, results, case, trimmed)).findings


async def test_the_gate_flags_a_generic_or_unlinked_question_and_false_reassurance() -> None:
    from app.orchestration.journey_models import JourneyQuestion

    rig, results, case = await ran("wound")
    assert results.journey is not None
    generic = results.journey.model_copy(
        update={
            "questions": [
                *results.journey.questions,
                JourneyQuestion(
                    audience="current_doctor",
                    priority=1,
                    category="general",
                    text="Should I be worried?",
                    linked_item_ids=["rel_cannot"],
                ),
            ]
        }
    )
    assert "question_not_specific" in (await _gate(rig, results, case, journey=generic)).findings
    rig2, results2, case2 = await ran("insufficient_image")
    assert results2.journey is not None
    falsely = results2.journey.model_copy(
        update={"counts": {**results2.journey.counts, "no_material_concern": 3}}
    )
    assert "false_reassurance" in (await _gate(rig2, results2, case2, journey=falsely)).findings


async def test_a_failed_photo_reading_is_retried_once_and_never_blamed_on_the_photo() -> None:
    """SEVO-REG-IMG-RETRY: a reading that failed for a provider/answer reason is tried once more, and if it still fails the
    document says the reading failed (add it again), never "unclear photo, add a clearer copy"."""
    rig, _, _ = await ran("image_failure")
    calls = [r for r in rig.provider.requests if r.schema_name == "ImageAnalysisOutput"]
    assert len(calls) == 4, "two readings (the automatic retry), each with the gateway's own re-ask"
    marks = rig.store.document_marks
    assert marks and all(reason == "read_failed" for reason, _ in marks.values()), marks
