import asyncio
import json

import pytest

from rohini import reviewers
from rohini.schemas import Concern, Hypothesis, SingleWriterViolation
from rohini.settings import RunConfig, named_config
from tests.helpers import Recorder, Scripted, make_ctx, mkfact, pack


def facts():
    return [mkfact(1, "lab_value", "Creatinine", "1.8", "mg/dL", "2024-03-12", "0.6-1.2"),
            mkfact(2, "lab_value", "Hemoglobin", "9.8", "g/dL", "2024-03-12", "12.0-15.5"),
            mkfact(3, "medicine", "Metformin", "500 mg", dose="500 mg", frequency="BD")]


def build(ctx):
    from rohini.case_builder import build_case
    build_case(ctx.record)
    return ctx


def cfg(**kw):
    return RunConfig(**{**named_config("B_full").model_dump(), **kw})


def test_interim_doctor_is_sealed_sees_no_other_reviewer_output():
    gw = Recorder()
    ctx = make_ctx(facts(), cfg=cfg(), gateway=gw, packs=[pack("nephro", "Kidney")])
    # pretend other reviewers already wrote proposals
    ctx.record.write("concerns", [Concern(id="con_SECRET1", text="Secret specialist concern text", origin="screen",
                                          fact_ids=["f1"])], "screen")
    ctx.record.write("hypotheses", [Hypothesis(id="hyp_SECRET2", label="Secret specialist hypothesis label",
                                               origin="specialist")], "deep_review")
    asyncio.run(reviewers.run_interim(ctx))
    task, payload = gw.payloads[-1]
    blob = json.dumps(payload)
    assert task == "interim_doctor" and "SECRET" not in blob and "Secret specialist" not in blob
    assert set(payload) == set(reviewers.SealedView.model_fields)         # only the allowed sections, by construction
    assert "source_passages" in payload and "[f1]" in payload["source_passages"]


def test_planner_never_sees_interim_output():
    gw = Recorder()
    ctx = make_ctx(facts(), cfg=cfg(), gateway=gw, packs=[pack("nephro", "Kidney")])
    asyncio.run(reviewers.run_interim(ctx))
    interim_texts = [c.text for c in ctx.record.concerns] + [h.label for h in ctx.record.hypotheses]
    assert interim_texts
    asyncio.run(reviewers.run_planner(ctx))
    task, payload = gw.payloads[-1]
    blob = json.dumps(payload, ensure_ascii=False)
    assert task == "planner" and set(payload) == set(reviewers.PlannerView.model_fields)
    for t in interim_texts:
        assert t not in blob
    for c in ctx.record.concerns:
        assert c.id not in blob


def test_assert_sealed_catches_contamination():
    ctx = make_ctx(facts(), gateway=Recorder())
    ctx.record.write("concerns", [Concern(id="con_x", text="A long enough concern text", origin="interim")],
                     "interim_doctor")
    with pytest.raises(reviewers.SealViolation):
        reviewers.assert_sealed(ctx, {"facts": [], "note": "A long enough concern text"})
    with pytest.raises(reviewers.SealViolation):
        reviewers.assert_sealed(ctx, {"ids": ["con_x"]})


def test_views_reject_extra_fields():
    with pytest.raises(Exception):
        reviewers.PlannerView(language="en", goal="", facts=[], medicines=[], conflicts=[], packs=[],
                              interim_concerns=["leak"])


def test_single_writer_reviewers_cannot_cross_write():
    ctx = make_ctx(facts())
    with pytest.raises(SingleWriterViolation):
        ctx.record.write("hypotheses", [Hypothesis(id="h", label="x")], "planner")
    with pytest.raises(SingleWriterViolation):
        ctx.record.write("domain_findings", [], "interim_doctor")


def test_screen_batches_and_every_pack_gets_an_outcome():
    packs = [pack(f"d{i:02d}", f"Domain {i}", info=("creatinine",), checklist=("creatinine",)) for i in range(23)]
    gw = Recorder()
    ctx = make_ctx(facts(), cfg=cfg(screen=True), gateway=gw, packs=packs)
    asyncio.run(reviewers.run_screen(ctx))
    assert [t for t, _ in gw.payloads].count("screen") == 3                     # 10 + 10 + 3
    fd = {f.domain_id: f for f in ctx.record.domain_findings}
    assert set(fd) == {p.domain_id for p in packs}
    assert all(f.outcome in ("concern", "no_signal", "cannot_tell") for f in fd.values())


def test_screen_missing_answer_is_cannot_tell_and_concern_needs_facts():
    gw = Scripted(screen=lambda p, n: {"results": [{"domain_id": "d00", "outcome": "concern", "fact_ids": ["nope"],
                                                    "note": "x"}]})
    packs = [pack("d00"), pack("d01")]
    ctx = make_ctx(facts(), cfg=cfg(screen=True), gateway=gw, packs=packs)
    asyncio.run(reviewers.run_screen(ctx))
    fd = {f.domain_id: f for f in ctx.record.domain_findings}
    assert fd["d00"].outcome == "cannot_tell" and fd["d01"].outcome == "cannot_tell"
    assert not ctx.record.concerns


def test_deep_reviews_limit_8_overflow_listed_never_dropped():
    packs = [pack(f"d{i:02d}", f"Domain {i}", info=("creatinine",), checklist=("creatinine",)) for i in range(12)]
    gw = Recorder()
    ctx = make_ctx(facts(), cfg=cfg(deep_review=True, planner=False, screen=True), gateway=gw, packs=packs)
    asyncio.run(reviewers.run_screen(ctx))
    info = asyncio.run(reviewers.run_deep_reviews(ctx, []))
    assert len(info["selected"]) == 8 and len(info["overflow"]) == 4
    assert [t for t, _ in gw.payloads].count("deep_review") == 8
    over = [c for c in ctx.record.concerns if c.origin == "overflow"]
    assert {c.domain_id for c in over} == set(info["overflow"])               # listed, never silently dropped
    assert set(info["selected"]) | set(info["overflow"]) == {p.domain_id for p in packs}


def test_medication_safety_always_reviewed_when_medicines_present():
    packs = [pack("nephro", "Kidney"), pack("medication_safety", "Medication safety")]
    gw = Recorder()
    ctx = make_ctx(facts(), cfg=cfg(deep_review=True, planner=False, screen=False), gateway=gw, packs=[packs[0]],
                   all_packs=packs)
    build(ctx)
    info = asyncio.run(reviewers.run_deep_reviews(ctx, []))
    assert info["selected"] == ["medication_safety"]                           # even if not enabled and not planned
    ctx2 = build(make_ctx(facts(), cfg=cfg(deep_review=True), gateway=Recorder(), packs=packs))
    assert reviewers.select_deep_domains(ctx2, ["nephro"])[0][0].domain_id == "medication_safety"


def test_no_medicines_no_forced_medication_review_and_missing_pack_is_visible():
    only_labs = [f for f in facts() if f.kind != "medicine"]
    ctx = make_ctx(only_labs, cfg=cfg(deep_review=True), gateway=Recorder(), packs=[pack("nephro")])
    sel, _ = reviewers.select_deep_domains(ctx, [])
    assert sel == []
    ctx = build(make_ctx(facts(), cfg=cfg(deep_review=True), gateway=Recorder(), packs=[pack("nephro")]))
    asyncio.run(reviewers.run_deep_reviews(ctx, []))
    assert any("Medication Safety checklist is installed" in c.text for c in ctx.record.concerns)


def test_deep_review_failure_of_one_domain_is_listed_not_hidden():
    calls = {"n": 0}

    def flaky(payload, n):
        if payload["pack"]["domain_id"] == "d01":
            return RuntimeError("x")
        return {"outcome": "no_signal", "concerns": [], "hypotheses": [], "note": ""}
    gw = Scripted(deep_review=flaky)
    packs = [pack("d00"), pack("d01")]
    ctx = make_ctx(facts(), cfg=cfg(deep_review=True, planner=False), gateway=gw, packs=packs)
    info = asyncio.run(reviewers.run_deep_reviews(ctx, ["d00", "d01"]))
    assert info["failed"] == ["d01"] and any("did not finish" in c.text for c in ctx.record.concerns)


def test_challenger_single_round_one_call():
    gw = Recorder()
    ctx = make_ctx(facts(), cfg=cfg(challenger=True), gateway=gw)
    asyncio.run(reviewers.run_challenger(ctx))
    assert [t for t, _ in gw.payloads].count("challenger") == 1
    assert {c.origin for c in ctx.record.concerns} == {"challenger"}          # mock: uncovered out-of-range values


def test_concern_fact_ids_are_validated_against_record():
    gw = Scripted(interim_doctor={"hypotheses": [], "concerns": [{"text": "A concern", "fact_ids": ["f1", "ghost"]}]})
    ctx = make_ctx(facts(), cfg=cfg(interim_doctor=True), gateway=gw)
    asyncio.run(reviewers.run_interim(ctx))
    assert ctx.record.concerns[0].fact_ids == ["f1"]
