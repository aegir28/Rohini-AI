"""trace.v1 and the result projections.

Every non-template statement of a finished report must trace down to a verified fact on a page with a bounded quote;
a statement that cannot is never shown. The projections reshape stored artifacts into the contracts the screens
already use, without making a month look like a day or placing an undated finding on the line."""

import uuid

import pytest

from app.docintel.timeline import Timeline
from app.orchestration.context import build_case_context
from app.orchestration.contracts import CaseContext, TimelineEntry
from app.orchestration.results import (
    RunResults,
    evidence_data,
    parse_results,
    perspectives_data,
    timeline_data,
    trace_sources,
    with_states,
)
from app.orchestration.trace import Tracer, enforce
from app.schemas.questions import Question
from app.schemas.report import PatientReport, ReportItem
from app.schemas.trace import Trace, TraceNode
from tests.medical_fixtures import INPUTS, fx, texts_for
from tests.orch_support import drive, make_rig

pytestmark = pytest.mark.anyio


async def finished_run() -> tuple[RunResults, PatientReport]:
    rig = await make_rig()
    await drive(rig)
    rows = [
        (a.kind, a.key, a.status, a.payload)
        for (rid, _k, _key), a in rig.store.artifacts.items()
        if rid == rig.run_id
    ]
    results = parse_results(rig.run_id, uuid.uuid4(), "case_analysis", rows)
    assert results.report is not None and results.context is not None
    return results, results.report


def walk(node: TraceNode) -> list[TraceNode]:
    return [node, *[n for child in node.children for n in walk(child)]]


def non_template(report: PatientReport) -> list[ReportItem]:
    return [i for s in report.sections for i in s.items if i.kind != "template"]


# ══ every report statement traces to a page ═══════════════════════════════════════════════════════════
async def test_every_non_template_statement_traces_to_a_verified_fact_with_document_page_and_quote() -> None:
    results, report = await finished_run()
    tracer = Tracer(trace_sources(results))
    items = non_template(report)
    assert items, "the fixture report has patient-visible statements"
    for item in items:
        assert item.id and tracer.problem(item.id, item.kind) is None, item.id
        trace = tracer.trace(item.id)
        assert trace is not None and trace.schema_version == "trace.v1" and trace.item_id == item.id
        facts = [n for n in walk(trace.root) if n.level == "fact"]
        if item.kind == "patient_fact":
            assert facts, f"{item.id} reaches no fact"
        for f in facts:
            assert f.source is not None and f.source.doc_id and f.source.page >= 1
            assert 0 < len(f.source.snippet) <= 300  # a bounded quote


async def test_the_chain_runs_report_to_synthesis_to_claim_to_fact() -> None:
    results, report = await finished_run()
    tracer = Tracer(trace_sources(results))
    syn_item = next(i for i in non_template(report) if i.id and i.id.startswith("syn_"))
    trace = tracer.trace(syn_item.id or "")
    assert trace is not None
    levels = [n.level for n in walk(trace.root)]
    assert levels[0] == "synthesis" and "verification" in levels and levels[-1] == "fact"
    fact = next(n for n in walk(trace.root) if n.level == "fact")
    assert fact.source is not None
    assert "Metformin" in fact.source.snippet or "HbA1c" in fact.source.snippet


async def test_the_trace_is_deterministic_and_validates_against_the_contract() -> None:
    results, report = await finished_run()
    first = [Tracer(trace_sources(results)).trace(i.id or "") for i in non_template(report)]
    second = [Tracer(trace_sources(results)).trace(i.id or "") for i in non_template(report)]
    assert [t.model_dump(mode="json") if t else None for t in first] == [
        t.model_dump(mode="json") if t else None for t in second
    ]
    for t in first:
        assert t is not None and Trace.model_validate(t.model_dump(mode="json"))


async def test_questions_timeline_and_cross_review_rows_trace_too() -> None:
    results, _ = await finished_run()
    tracer = Tracer(trace_sources(results))
    assert results.questions and results.cross is not None
    for q in results.questions:
        assert tracer.problem(q.id, "interpretation") is None
    for row in results.cross.rows:
        assert tracer.trace(row.id) is not None
    for event in results.context.timeline_detail.events if results.context else []:
        node = tracer.trace(event.id)
        assert node is not None and node.root.level == "timeline"


async def test_uncertainty_and_conflict_survive_in_the_trace() -> None:
    facts = [
        fx("a", "doc_a", "medication", "Metformin 500 mg twice daily"),
        fx("b", "doc_b", "medication", "Metformin 1000 mg twice daily"),
        fx("c", "doc_a", "diagnosis", "Possible anaemia", date="about 2019"),
    ]
    ctx = build_case_context(INPUTS, facts, [], 0, texts_for(facts))
    tracer = Tracer(trace_sources(RunResults(uuid.uuid4(), uuid.uuid4(), "case_analysis", context=ctx)))
    a, c = tracer.trace("a"), tracer.trace("c")
    assert a is not None and a.root.flag == "disagreement"  # a conflict is carried, not hidden
    assert c is not None and c.root.flag == "uncertain"  # an approximate, suspected finding is flagged


# ══ invalid provenance is refused ═════════════════════════════════════════════════════════════════════
async def test_a_statement_with_an_unknown_id_cannot_be_traced() -> None:
    results, _ = await finished_run()
    tracer = Tracer(trace_sources(results))
    assert tracer.trace("syn_does_not_exist") is None
    assert tracer.problem("syn_does_not_exist", "patient_fact") == "untraceable_unknown_id"


async def test_a_statement_that_cites_a_missing_fact_is_dangling() -> None:
    results, _ = await finished_run()
    assert results.synthesis is not None
    broken = results.synthesis.items[0].model_copy(update={"derived_from": ["f_not_a_real_fact"]})
    results.synthesis = results.synthesis.model_copy(update={"items": [broken, *results.synthesis.items[1:]]})
    results.journey = None  # the journey's own nodes resolve first; this checks the synthesis path alone
    tracer = Tracer(trace_sources(results))
    assert tracer.problem(broken.id, "patient_fact") == "untraceable_dangling_reference"


async def test_a_fact_whose_trail_was_not_verified_is_not_evidence() -> None:
    results, report = await finished_run()
    assert results.context is not None
    results.context = results.context.model_copy(
        update={
            "facts": [
                f.model_copy(
                    update={"extraction": f.extraction.model_copy(update={"provenance": "unchecked"})}
                )
                for f in results.context.facts
            ]
        }
    )
    tracer = Tracer(trace_sources(results))
    patient_fact = next(i for i in non_template(report) if i.id and i.id.startswith("med_"))
    assert tracer.problem(patient_fact.id or "", "patient_fact") == "untraceable_fact_unverified"


async def test_a_quote_longer_than_the_bound_is_not_traceable() -> None:
    results, report = await finished_run()
    assert results.context is not None
    results.context = results.context.model_copy(
        update={"facts": [f.model_copy(update={"snippet": "x" * 301}) for f in results.context.facts]}
    )
    tracer = Tracer(trace_sources(results))
    med = next(i for i in non_template(report) if i.id and i.id.startswith("med_"))
    assert tracer.problem(med.id or "", "patient_fact") == "untraceable_fact_unverified"


async def test_a_factual_statement_with_no_fact_behind_it_is_refused() -> None:
    results, _ = await finished_run()
    tracer = Tracer(trace_sources(results))
    claim_without_fact = next((c for c in results.claims if not c.patient_fact_ids), None)
    if claim_without_fact is not None:
        assert tracer.problem(claim_without_fact.id, "patient_fact") == "untraceable_no_fact"
    # a statement about external evidence needs a source; there is no external corpus, so none can qualify
    some_claim = results.claims[0].id
    assert tracer.problem(some_claim, "external_evidence") == "untraceable_no_source"


# ══ the gate ══════════════════════════════════════════════════════════════════════════════════════════
async def test_the_gate_removes_untraceable_statements_and_keeps_fixed_notes() -> None:
    results, report = await finished_run()
    ghost = ReportItem(
        id="ghost_1", text="A claim with no source at all.", kind="patient_fact", evidence_ids=["nope"]
    )
    no_id = ReportItem.model_construct(
        id=None, text="No id.", kind="interpretation", evidence_ids=[], flag=None, meta=None
    )
    sections = [
        s.model_copy(update={"items": [*s.items, ghost, no_id]}) if s.number == 1 else s
        for s in report.sections
    ]
    polluted = report.model_copy(update={"sections": sections})
    cleaned, removed = enforce(polluted, Tracer(trace_sources(results)))
    assert removed == {"untraceable_unknown_id": 1, "untraceable_no_id": 1}
    texts = [i.text for s in cleaned.sections for i in s.items]
    assert "A claim with no source at all." not in texts and "No id." not in texts
    assert [i.text for s in cleaned.sections for i in s.items if i.kind == "template"] == [
        i.text for s in report.sections for i in s.items if i.kind == "template"
    ]
    clean_again, none_removed = enforce(cleaned, Tracer(trace_sources(results)))
    assert none_removed == {} and clean_again == cleaned  # idempotent; a traceable report is untouched


async def test_an_emptied_section_gets_its_fixed_honest_note() -> None:
    results, report = await finished_run()
    lone = ReportItem(id="ghost_2", text="Only item.", kind="patient_fact", evidence_ids=["nope"])
    target = next(s for s in report.sections if s.number == 7)  # has a fixed note when empty
    sections = [s.model_copy(update={"items": [lone]}) if s.number == 7 else s for s in report.sections]
    cleaned, _ = enforce(report.model_copy(update={"sections": sections}), Tracer(trace_sources(results)))
    section = next(s for s in cleaned.sections if s.number == 7)
    assert [i.kind for i in section.items] == ["template"] and target.number == 7


async def test_the_pipeline_never_ships_a_statement_the_gate_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    real = Tracer.problem

    def refuse_perspectives(self: Tracer, item_id: str, kind: str) -> str | None:
        return "untraceable_unknown_id" if item_id.startswith("j_miss_") else real(self, item_id, kind)

    monkeypatch.setattr(Tracer, "problem", refuse_perspectives)
    rig = await make_rig()
    await drive(rig)
    art = await rig.store.get_artifact(rig.run_id, "report")
    stage = await rig.store.get_artifact(rig.run_id, "stage", "final_report")
    assert art is not None and stage is not None
    report = PatientReport.model_validate(art.payload)
    assert not any(i.id and i.id.startswith("j_miss_") for s in report.sections for i in s.items)
    assert stage.payload["counts"]["removed_untraceable_items"] >= 1


# ══ projections ═══════════════════════════════════════════════════════════════════════════════════════
def ctx_from(facts: list) -> CaseContext:  # type: ignore[type-arg]
    return build_case_context(INPUTS, facts, [], 0, texts_for(facts))


def test_the_timeline_never_shows_a_month_a_year_or_a_range_as_an_exact_day() -> None:
    facts = [
        fx("e1", "doc_a", "lab_result", "HbA1c 8.2 %", date="12 April 2026"),
        fx("e2", "doc_a", "imaging_finding", "MRI of the lumbar spine shows a bulge", date="March 2026"),
        fx("e3", "doc_a", "diagnosis", "Hypertension", date="about 2018"),
        fx("e4", "doc_a", "hospitalization", "Admission", date="10 Jan 2026 to 14 Jan 2026"),
        fx("e5", "doc_a", "symptom", "Chest tightness"),
    ]
    data = timeline_data(ctx_from(facts))
    by_fact = {e.fact_id: e for e in data.events}
    assert [by_fact[f].precision for f in ("e1", "e2", "e3", "e4")] == ["day", "month", "approx", "approx"]
    assert "From 2026-01-10 to 2026-01-14" in by_fact["e4"].detail
    assert "as written" in by_fact["e3"].detail
    dates = [e.date for e in data.events]
    assert dates == sorted(dates)
    assert "e5" not in by_fact  # undated: never placed
    assert [g.id for g in data.gaps] == ["gap_e5"] and data.gaps[0].after_event_id == data.events[-1].id


def test_a_conflict_is_carried_on_the_timeline_event_and_the_checks_say_so() -> None:
    facts = [
        fx("d1", "doc_a", "surgery", "Appendectomy", date="2019"),
        fx("d2", "doc_b", "surgery", "Appendectomy", date="2020"),
    ]
    data = timeline_data(ctx_from(facts))
    assert all(e.conflict and "kept" in e.conflict for e in data.events)
    assert any("difference" in c for c in data.checks)


def test_with_no_dated_event_the_undated_findings_are_a_check_not_a_gap() -> None:
    data = timeline_data(ctx_from([fx("u1", "doc_a", "symptom", "Cough")]))
    assert data.events == [] and data.gaps == [] and any("no readable date" in c for c in data.checks)


def test_a_context_stored_before_the_evidence_layer_still_yields_a_timeline() -> None:
    ctx = ctx_from([fx("o1", "doc_a", "lab_result", "HbA1c 8.2 %", date="12 April 2026")]).model_copy(
        update={
            "timeline_detail": Timeline(events=[], undated=[]),
            "timeline": [TimelineEntry(id="tl_o1", date="2026-04-12", title="HbA1c", fact_id="o1")],
        }
    )
    data = timeline_data(ctx)
    assert [(e.id, e.precision) for e in data.events] == [("tl_o1", "day")]


async def test_perspectives_and_evidence_come_from_the_stored_artifacts() -> None:
    results, _ = await finished_run()
    persp = perspectives_data(results)
    assert persp is not None and {r.specialist for r in persp.reports} == {
        "general_medicine",
        "medication_safety",
    }
    assert [s.specialist for s in persp.routing.selected] == [r.specialist for r in persp.reports]
    evidence = evidence_data(results)
    assert (
        evidence is not None and evidence.sources == [] and evidence.claims
    )  # no external corpus: none listed
    removed_visible = [c for c in evidence.claims if c.removed]
    assert all(c.removal_reason for c in removed_visible)  # a removed claim stays visible with its reason


async def test_the_persons_question_edits_are_laid_over_the_ai_questions_without_changing_them() -> None:
    results, _ = await finished_run()
    original = [q.model_copy() for q in results.questions]
    qid = results.questions[0].id
    merged = with_states(results.questions, {qid: ("answered", "asked on Monday")})
    assert merged[0].status == "answered" and merged[0].note == "asked on Monday"
    assert merged[1:] == results.questions[1:] and results.questions == original
    assert all(isinstance(q, Question) for q in merged)


def test_an_artifact_that_no_longer_validates_is_left_out_not_served_raw() -> None:
    rows: list[tuple[str, str, str, dict[str, object]]] = [
        ("report", "-", "ok", {"schema_version": "report.v2", "oops": True}),
        ("questions", "-", "ok", {"questions": [{"id": "x"}]}),
    ]
    results = parse_results(uuid.uuid4(), uuid.uuid4(), "case_analysis", rows)
    assert results.report is None and results.questions == []


def test_trace_sources_for_a_comparison_use_both_runs_facts() -> None:
    a = RunResults(
        uuid.uuid4(), uuid.uuid4(), "case_analysis", context=ctx_from([fx("a1", "doc_a", "symptom", "Cough")])
    )
    b = RunResults(
        uuid.uuid4(),
        uuid.uuid4(),
        "second_opinion",
        context=ctx_from([fx("b1", "doc_b", "symptom", "Fever")]),
    )
    tracer = Tracer(trace_sources(a, b))
    assert tracer.trace("a1") is not None and tracer.trace("b1") is not None


# ══ a cited reference is evidence; an invented one still is not (run e2c949b4) ═════════════════════════
async def _finding_citing(source_id: str) -> tuple[RunResults, str, str]:
    """A finished run in which one specialist finding (kind interpretation, with its verified facts) cites `source_id`."""
    from app.casemodel import knowledge

    results, _ = await finished_run()
    for n, r in enumerate(results.reports):
        pack = knowledge.sources_for(r.specialist)
        finding = next((f for f in r.findings if f.fact_refs and f.kind != "external_evidence"), None)
        if pack and finding is not None:
            cited = finding.model_copy(update={"source_ids": [source_id.replace("{pack}", pack[0].id)]})
            findings = [cited if f.id == finding.id else f for f in r.findings]
            results.reports[n] = r.model_copy(update={"findings": findings})
            return results, f"persp_{r.specialist}_{finding.id}", pack[0].id
    pytest.skip("no reporting specialist with a knowledge pack and a fact-backed finding in this fixture")


async def test_a_finding_that_cites_its_specialists_knowledge_pack_is_traceable() -> None:
    results, item_id, pack_id = await _finding_citing("{pack}")
    results.journey = None  # the specialist finding itself is under test
    tracer = Tracer(trace_sources(results))
    assert tracer.problem(item_id, "interpretation") is None
    node = tracer.trace(item_id)
    assert node is not None
    sources = [n for n in walk(node.root) if n.level == "evidence_source"]
    assert [n.id for n in sources] == [pack_id] and sources[0].external_source is not None


async def test_a_finding_that_cites_a_source_nobody_provided_is_still_untraceable() -> None:
    results, item_id, _ = await _finding_citing("kp-invented-checklist#9")
    results.journey = None
    tracer = Tracer(trace_sources(results))
    assert tracer.problem(item_id, "interpretation") == "untraceable_dangling_reference"
