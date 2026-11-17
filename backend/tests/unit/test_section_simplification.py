"""An over-limit section (a long section 3) is simplified safely when it can be, and left as it is when it
cannot. The thresholds (8.0 overall, 10.0 per section) are not touched; a rewrite is kept only if it keeps every
number and negation, adds none, is not cut down to a stub, makes the section easier and stays safe."""

import json
from collections.abc import Callable

import pytest

from app.ai.types import ModelRequest, ProviderUnavailableError
from app.orchestration import report as report_module
from app.orchestration.policy import OrchestrationPolicy
from app.orchestration.service import SIMPLIFY_BATCH_ITEMS, _faithful_rewrite
from app.orchestration.verification import negates, unsupported_numbers
from app.orchestration.wire import make
from app.safety.readability import grade_level
from app.schemas.report import PatientReport, ReportItem
from tests.orch_support import Rig, drive, make_rig

pytestmark = pytest.mark.anyio

POLICY = OrchestrationPolicy.from_file()
LIMIT, OVERALL = POLICY.reading.max_section_grade, POLICY.reading.max_grade
N = 60  # timeline entries: more than one rewrite batch


def hard(i: int) -> str:
    return (
        f"Echocardiographic assessment number {i} demonstrated hypertrophic cardiomyopathy with "
        f"electrocardiographic abnormalities and cardiovascular complications on 12 March 2026, value 8.{1 + i % 9} %."
    )


def easy(i: int) -> str:
    return f"Heart scan number {i} showed a thick heart muscle and a changed heart tracing on 12 March 2026, value 8.{1 + i % 9} %."


def entries(count: int = N) -> list[ReportItem]:
    return [
        make(
            ReportItem,
            id=f"tl_f_{i}",
            text=hard(i),
            kind="patient_fact",
            evidence_ids=[f"ev_f_{i}"],
            meta={"date": "2026-03-12"},
        )
        for i in range(count)
    ]


def simplifier(
    rewrite: Callable[[int, str], str], seen: list[ModelRequest] | None = None
) -> Callable[[ModelRequest], str]:
    def respond(request: ModelRequest) -> str:
        if seen is not None:
            seen.append(request)
        items = json.loads(request.messages[1].content)
        return json.dumps(
            {"items": [{"id": k, "text": rewrite(int(k.rsplit("_", 1)[1]), v)} for k, v in items.items()]}
        )

    return respond


async def hard_report(rig: Rig, count: int = N) -> PatientReport:
    await drive(rig)
    built = await rig.service.final_report(rig.run_id)
    assert built is not None
    # The test rig names its documents by a long id, which reads hard; give the sources plain titles so the only
    # over-limit section is the one under test.
    plain = [
        i.model_copy(update={"text": "Your case records."}) if i.kind != "template" else i
        for i in built.sections[10].items
    ]
    sections = [
        s.model_copy(update={"items": entries(count)})
        if s.number == 3
        else s.model_copy(update={"items": plain})
        if s.number == 11
        else s
        for s in built.sections
    ]
    return built.model_copy(update={"sections": sections})


def grade(built: PatientReport, number: int) -> float:
    return report_module.reading_diagnostics(built)[f"s{number}"]


async def run_of(rig: Rig):  # type: ignore[no-untyped-def]
    run = await rig.store.get_run(rig.run_id)
    assert run is not None
    return run


def test_the_fixture_text_really_is_over_the_unchanged_limits() -> None:
    assert (OVERALL, LIMIT) == (8.0, 10.0), "the thresholds are not changed"
    assert grade_level(" ".join(hard(i) for i in range(5))) > LIMIT
    assert grade_level(" ".join(easy(i) for i in range(5))) <= LIMIT


async def test_an_over_limit_section_3_is_simplified_below_the_limit_without_changing_anything_else() -> None:
    seen: list[ModelRequest] = []
    rig = await make_rig(responders={"SimplifiedModelOutput": simplifier(lambda i, _: easy(i), seen)})
    built = await hard_report(rig)
    assert grade(built, 3) > LIMIT
    assert "section_3_above_limit" in report_module.reading_findings(built, OVERALL, LIMIT)
    out, changed = await rig.service._simplify_if_hard(await run_of(rig), built)
    assert changed and grade(out, 3) <= LIMIT
    before = next(s for s in built.sections if s.number == 3)
    after = next(s for s in out.sections if s.number == 3)
    assert [i.id for i in after.items] == [i.id for i in before.items], "same items, same order"
    assert [i.evidence_ids for i in after.items] == [i.evidence_ids for i in before.items], "citations kept"
    assert [(i.kind, i.meta) for i in after.items] == [(i.kind, i.meta) for i in before.items]
    assert all("12 March 2026" in i.text and "8." in i.text for i in after.items), "numbers and dates kept"
    for a, b in zip(out.sections, built.sections, strict=True):
        if a.number != 3:
            assert a == b, "no other section is touched"
    assert report_module.reading_findings(out, OVERALL, LIMIT) == [] or all(
        "section_3" not in f for f in report_module.reading_findings(out, OVERALL, LIMIT)
    )


async def test_each_request_carries_one_sections_items_in_bounded_batches() -> None:
    seen: list[ModelRequest] = []
    rig = await make_rig(responders={"SimplifiedModelOutput": simplifier(lambda i, _: easy(i), seen)})
    built = await hard_report(rig)
    await rig.service._simplify_if_hard(await run_of(rig), built)
    sizes = [len(json.loads(r.messages[1].content)) for r in seen]
    assert sum(sizes) == N and max(sizes) <= SIMPLIFY_BATCH_ITEMS and len(sizes) == 3
    assert all(set(json.loads(r.messages[1].content)) <= {f"tl_f_{i}" for i in range(N)} for r in seen)


def _items(built: PatientReport, number: int) -> list[str]:
    return [i.text for s in built.sections if s.number == number for i in s.items]


def assert_only_facts_kept(before: PatientReport, after: PatientReport, label: str) -> None:
    """Whatever happened to the wording, every number and negation of each item is kept and none is added."""
    for a, b in zip(_items(before, 3), _items(after, 3), strict=True):
        assert not unsupported_numbers(b, a) and not unsupported_numbers(a, b), label
        assert negates(a) == negates(b), label


@pytest.mark.parametrize(
    ("label", "bad"),
    [
        (
            "a number is dropped",
            lambda i, _: f"Heart scan number {i} showed a thick heart muscle on 12 March 2026.",
        ),
        ("a number is added", lambda i, _: easy(i) + " It also showed a value of 99.9 %."),
        ("a negation is added", lambda i, _: easy(i).replace("showed", "did not show")),
        ("it is cut to a stub", lambda i, _: "Heart scan."),
        ("it is empty", lambda i, _: "  "),
    ],
)
async def test_an_unfaithful_rewrite_is_refused_and_never_used(
    label: str, bad: Callable[[int, str], str]
) -> None:
    rig = await make_rig(responders={"SimplifiedModelOutput": simplifier(bad)})
    built = await hard_report(rig, count=10)
    out, _ = await rig.service._simplify_if_hard(await run_of(rig), built)
    text = " ".join(_items(out, 3))
    # The model's unfaithful text is never put in the report. The only change allowed is the deterministic
    # plain-language pass (everyday words, shorter sentences), which keeps every number and negation.
    for marker in ("Heart scan", "99.9", "did not show"):
        assert marker not in text, label
    assert_only_facts_kept(built, out, label)
    assert grade(out, 3) <= grade(built, 3), "never harder than before"


async def test_a_provider_failure_does_not_break_the_report_and_keeps_every_fact() -> None:
    def down(_: ModelRequest) -> str:
        raise ProviderUnavailableError()

    rig = await make_rig(responders={"SimplifiedModelOutput": down})
    built = await hard_report(rig, count=10)
    out, _ = await rig.service._simplify_if_hard(await run_of(rig), built)
    assert_only_facts_kept(built, out, "provider down")
    assert [s.number for s in out.sections] == [s.number for s in built.sections]


async def test_a_section_that_only_gets_harder_or_equal_is_not_accepted() -> None:
    rig = await make_rig(
        responders={"SimplifiedModelOutput": simplifier(lambda i, v: v)}
    )  # returns it unchanged
    built = await hard_report(rig, count=10)
    out, changed = await rig.service._simplify_if_hard(await run_of(rig), built)
    assert not changed and out == built


async def test_a_report_that_meets_the_requirement_makes_no_model_call() -> None:
    seen: list[ModelRequest] = []
    rig = await make_rig(responders={"SimplifiedModelOutput": simplifier(lambda i, _: easy(i), seen)})
    await drive(rig)
    built = await rig.service.final_report(rig.run_id)
    assert built is not None and report_module.reading_findings(built, OVERALL, LIMIT) == []
    out, changed = await rig.service._simplify_if_hard(await run_of(rig), built)
    assert not changed and out == built and seen == []


def test_the_faithfulness_rules_in_one_place() -> None:
    original = "Your HbA1c on 12 March 2026 was 8.2 %, and there was no kidney problem."
    assert _faithful_rewrite(
        original, "Your HbA1c was 8.2 % on 12 March 2026, and there was no kidney problem."
    )
    assert not _faithful_rewrite(
        original, "Your HbA1c was 8.2 % on 12 March 2026, and there was a kidney problem."
    )
    assert not _faithful_rewrite(original, "Your HbA1c was 8.2 %, and there was no kidney problem.")
    assert not _faithful_rewrite(original, "Your HbA1c was 8.2 % on 12 March 2026 and 3 other values.")
