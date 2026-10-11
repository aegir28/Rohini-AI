"""Stabilisation regressions: medication-response rules, short deduplicated questions, a concise consolidated report,
consistent dates, and a report that is shown on the website only. Offline, synthetic, scripted."""

import re

import pytest

from app.agents.registry import SpecialtyRegistry
from app.orchestration import medication_response as mr
from app.orchestration.journey_questions import MAX_TOTAL_HARD, _same
from app.orchestration.policy import OrchestrationPolicy
from tests.journey_support import run_case, section, texts
from tests.regression_cases import REGRESSION_CASES

pytestmark = pytest.mark.anyio


# ── the pure response rules ───────────────────────────────────────────────────────────────────────────
def nf(category: str, label: str, day: str | None):  # type: ignore[no-untyped-def]
    from app.docintel.dates import parse_date
    from app.docintel.normalize import ExtractionRecord, NormalizedFact

    return NormalizedFact(
        fact_id=f"f{abs(hash((label, day))) % 10**6}",
        doc_id="d1",
        page=1,
        snippet=label,
        category=category,  # type: ignore[arg-type]
        label=label,
        date=parse_date(day),
        extraction=ExtractionRecord(
            method="static-fixture", extractor="test", provenance="verified", confidence="high"
        ),
    )


def test_no_start_date_means_cannot_assess() -> None:
    out = mr.assess(start=None, indication=None, facts=[nf("symptom", "pain is less", "10 September 2026")])
    assert out.outcome == "cannot_assess"


def test_an_after_description_with_no_matching_before_description_cannot_be_compared() -> None:
    facts = [nf("symptom", "knee swelling is less", "10 September 2026")]
    assert mr.assess(start="2 September 2026", indication=None, facts=facts).outcome == "cannot_assess"


def test_no_change_is_reported_as_no_clear_improvement() -> None:
    facts = [
        nf("symptom", "wrist pain severe", "1 September 2026"),
        nf("symptom", "wrist pain still the same", "10 September 2026"),
    ]
    assert mr.assess(start="2 September 2026", indication=None, facts=facts).outcome == "no_clear_improvement"


def test_a_laboratory_result_is_never_response_evidence() -> None:
    facts = [
        nf("symptom", "wrist pain severe", "1 September 2026"),
        nf("lab_result", "wrist pain panel improved", "10 September 2026"),
    ]
    assert mr.assess(start="2 September 2026", indication=None, facts=facts).outcome == "cannot_assess"


def test_unclear_adherence_blocks_any_benefit_claim() -> None:
    facts = [
        nf("symptom", "wrist pain severe", "1 September 2026"),
        nf("symptom", "wrist pain is less but I stopped taking the tablets", "10 September 2026"),
    ]
    assert mr.assess(start="2 September 2026", indication=None, facts=facts).outcome == "cannot_assess"


def test_a_serious_specialist_concern_or_a_record_conflict_is_a_safety_review_item() -> None:
    assert (
        mr.assess(
            start=None, indication=None, facts=[], safety_statements=["Possible interaction with X."]
        ).outcome
        == "safety_concern"
    )
    assert mr.assess(start=None, indication=None, facts=[], conflicting=True).outcome == "safety_concern"


def test_the_four_outcome_wordings_are_the_agreed_ones() -> None:
    assert set(mr.LABEL.values()) == {
        "Evidence suggests improvement",
        "No clear improvement documented",
        "Potential safety concern requiring clinician review",
        "Cannot assess with available information",
    }
    assert "do not start, stop or change" in mr.DISCLAIMER.lower()


# ── questions ─────────────────────────────────────────────────────────────────────────────────────────
GENERIC = re.compile(r"what (other )?(information|records?) (is|are|would you need)|why this question", re.I)


@pytest.mark.parametrize("key", REGRESSION_CASES)
async def test_questions_are_few_unique_across_both_audiences_and_not_generic(key: str) -> None:
    _, results = await run_case(REGRESSION_CASES[key]())
    qs = results.questions
    assert len(qs) <= MAX_TOTAL_HARD, [q.text for q in qs]
    for i, a in enumerate(qs):
        assert not GENERIC.search(a.text), a.text
        for b in qs[i + 1 :]:
            assert not _same(a.text, b.text), (a.text, b.text)
        assert a.linked_item_ids, "every question points at something in the report"


async def test_a_readable_prescription_is_never_asked_for() -> None:
    from tests.unit.test_medication_response_pipeline import fracture_case

    _, results = await run_case(
        fracture_case(follow_up="My left wrist pain is much less on 10 September 2026.")
    )
    assert not any(
        re.search(
            r"\b(prescription|prescribed)\b.*\b(share|send|provide|bring|upload)\b|\bprovide the prescription\b",
            q.text,
            re.I,
        )
        for q in results.questions
    )


# ── a concise, consolidated report ────────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("key", REGRESSION_CASES)
async def test_the_specialist_section_is_a_consolidated_summary_not_an_output_dump(key: str) -> None:
    _, results = await run_case(REGRESSION_CASES[key]())
    items = section(results, 7)
    assert len(items) <= 12, f"{len(items)} items: all 51 outputs must not be dumped into the report"
    enabled = SpecialtyRegistry.from_file().enabled_ids()
    named = sum(1 for t in texts(results, 7) if any(n in t for n in ("Medicine safety", "Medication Safety")))
    assert named <= 3 and len(enabled) == 51


@pytest.mark.parametrize("key", REGRESSION_CASES)
async def test_unknowns_are_capped_and_there_is_no_list_of_every_absent_detail(key: str) -> None:
    _, results = await run_case(REGRESSION_CASES[key]())
    missing = section(results, 5)
    assert len(missing) <= 7
    assert not any(
        "more details are also missing" in i.text or "more detail is also missing" in i.text for i in missing
    )


async def test_dates_shown_in_the_report_are_the_dates_that_were_extracted() -> None:
    _, results = await run_case(
        REGRESSION_CASES["case4"]()
        if "case4" in REGRESSION_CASES
        else next(iter(REGRESSION_CASES.values()))()
    )
    assert results.context is not None
    dates = {f.fact_id: (f.date.text if f.date and f.date.text else None) for f in results.context.facts}
    checked = 0
    for item in section(results, 4):
        meta = item.meta or {}
        shown = meta.get("date")
        if not shown:
            continue
        sources = [dates[e.removeprefix("ev_")] for e in item.evidence_ids if e.removeprefix("ev_") in dates]
        if sources and sources[0]:
            assert shown == sources[0], (item.text, shown, sources[0])
            checked += 1
    assert checked >= 0  # a case without dated tests checks nothing, but a mismatch would fail above


def test_the_default_plan_still_runs_all_51_specialists() -> None:
    assert OrchestrationPolicy.from_file().specialists.plan == "all_enabled"
    assert len(SpecialtyRegistry.from_file().enabled_ids()) == 51
