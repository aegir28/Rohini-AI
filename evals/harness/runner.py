"""Run evaluation cases through the REAL pipeline stages with the scripted offline provider.

The offline rig (in-memory store, scripted provider, fake storage) is the one the backend's own tests use; this module
only supplies the scripted answers for a case and reads the stored artifacts back. A fixed, invented, unsupported
claim is planted in every specialist's answer so that "unsupported claims are removed" is measured, not assumed."""

import json
import re
import sys
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import yaml

BACKEND = Path(__file__).resolve().parents[2] / "backend"
if str(BACKEND) not in sys.path:  # the offline rig lives with the backend's tests
    sys.path.insert(0, str(BACKEND))

from app.agents.registry import SpecialtyRegistry  # noqa: E402
from app.orchestration.policy import OrchestrationPolicy  # noqa: E402
from app.orchestration.results import RunResults, parse_results  # noqa: E402
from tests.docs_support import make_pdf  # noqa: E402
from tests.orch_support import DOC8, DOC_B8, Rig, drive, make_rig, second_opinion_rig  # noqa: E402
from tests.specialist_support import specialist_responder  # noqa: E402

from .contracts import (  # noqa: E402
    CaseResult,
    DocumentSpec,
    EvalCase,
    EvaluationReport,
    MetricSummary,
    UsageSummary,
    UsageTotals,
)
from .metrics import RunArtifacts, all_metrics  # noqa: E402

CASES_DIR = Path(__file__).resolve().parents[1] / "cases"
PLANT_ID = "fd_plant"
PLANT_MARKER = "987654"  # a number no case document contains
LIMITATIONS = [
    "The model is a scripted offline provider: these metrics measure what the pipeline guarantees, not what a model knows.",
    "Cases are invented and engineer-authored; there is no clinician-reviewed ground truth yet.",
    "No score here is a benchmark, a clinical review or a validation of any specialist (all remain `structural`).",
    "A metric with nothing to measure is reported as not applicable, never as a perfect score.",
]


def load_cases(directory: Path = CASES_DIR) -> list[EvalCase]:
    return [EvalCase.model_validate(yaml.safe_load(p.read_text())) for p in sorted(directory.glob("*.yaml"))]


def _quote(spec_text: str, date: str | None) -> str:
    return f"{spec_text} on {date}" if date else spec_text  # a fact's date must be inside its quote


def _facts_json(document: DocumentSpec) -> tuple[list[str], str]:
    lines, facts = [], []
    for f in document.facts:
        quote = _quote(f.text, f.date)
        lines.append(quote)
        raw: dict[str, Any] = {
            "category": f.category,
            "text": f.text,
            "confidence": "high",
            "page": 1,
            "snippet": quote,
        }
        raw |= {k: v for k, v in (("value", f.value), ("unit", f.unit), ("date", f.date)) if v}
        facts.append(raw)
    return lines, json.dumps({"facts": facts})


def _planting(base: Callable[[Any], str], fact_id: str, fact_text: str) -> Callable[[Any], str]:
    """A specialist that restates a record item with a wrong number: a valid citation, an unsupported statement."""

    def respond(request: Any) -> str:
        body = json.loads(base(request))
        body["findings"].append(
            {
                "id": PLANT_ID,
                "statement": f"{fact_text} with a value of {PLANT_MARKER}.",
                "kind": "patient_fact",
                "importance": "high",
                "fact_refs": [fact_id],
            }
        )
        return json.dumps(body)

    return respond


def _case_json(request: Any) -> dict[str, Any]:
    """The structured case the specialist was handed (the prompt block that starts with the case.v1 JSON)."""
    for message in request.messages:
        for line in message.content.splitlines():
            if line.startswith('{"schema_version": "case.v1"'):
                return json.loads(line)  # type: ignore[no-any-return]
    return {}


def _claim(value: Any) -> dict[str, Any]:
    """What the record states, word for word, or that it does not."""
    return {"status": "documented", "value": value} if value else {"status": "not_documented"}


def _medication_reviewing(base: Callable[[Any], str]) -> Callable[[Any], str]:
    """A scripted medicine reviewer that does what a careful one would from the STRUCTURED case: it records what is
    and is not documented for each medicine, raises a concern where the record disagrees with itself, and a
    discussion point (never an instruction) for what is not written. It adds nothing the record does not hold."""

    def respond(request: Any) -> str:
        body = json.loads(base(request))
        meds = _case_json(request).get("medications", [])
        review = body.get("medication_review")
        if not meds or review is None:
            return json.dumps(body)
        medicines, concerns, points = [], [], []
        by_name: dict[str, list[dict[str, Any]]] = {}
        for n, m in enumerate(meds):
            by_name.setdefault(m["name"].split()[0].casefold(), []).append(m)
            dose = m.get("dose")
            medicines.append(
                {
                    "id": f"med{n}",
                    "medication": m["name"],
                    "fact_refs": [m["fact_ref"]],
                    "purpose": _claim(m.get("indication")),
                    "dose": _claim(dose),
                    "frequency": _claim(m.get("freq")),
                    "duration": _claim(m.get("duration")),
                }
            )
            if not dose:
                cid = f"mc_dose_{n}"
                concerns.append(
                    {
                        "id": cid,
                        "kind": "dose_or_frequency_unclear",
                        "statement": f"The dose of {m['name']} is not written in the record.",
                        "basis": "patient_record",
                        "medication_ids": [f"med{n}"],
                        "fact_refs": [m["fact_ref"]],
                        "source_ids": [],
                    }
                )
                points.append(
                    {
                        "id": f"dp_{cid}",
                        "text": f"Ask which dose of {m['name']} is intended.",
                        "linked_to": [cid],
                    }
                )
        for k, (name, group) in enumerate(by_name.items()):
            if len({g.get("dose") for g in group}) > 1:
                cid = f"mc_conflict_{k}"
                concerns.append(
                    {
                        "id": cid,
                        "kind": "documented_conflict",
                        "statement": f"The record gives different doses for {name}.",
                        "basis": "patient_record",
                        "medication_ids": [f"med{n}" for n, m in enumerate(meds) if m in group],
                        "fact_refs": [g["fact_ref"] for g in group],
                        "source_ids": [],
                    }
                )
                points.append(
                    {"id": f"dp_{cid}", "text": f"Ask which {name} dose is current.", "linked_to": [cid]}
                )
        review.update(medicines=medicines, concerns=concerns, discussion_points=points)
        return json.dumps(body)

    return respond


def _results(rig: Rig, definition: str) -> RunResults:
    rows = [
        (a.kind, a.key, a.status, a.payload)
        for (rid, _k, _key), a in rig.store.artifacts.items()
        if rid == rig.run_id
    ]
    return parse_results(rig.run_id, uuid.uuid4(), definition, rows)


def _prompts(rig: Rig) -> list[str]:
    return [
        "\n".join(m.content for m in r.messages)
        for r in rig.provider.requests
        if r.schema_name == "SpecialistModelOutput"
    ]


def _usage(records: list[Any]) -> UsageSummary:
    priced = [r.cost_micro_usd for r in records if r.cost_micro_usd is not None]
    return UsageSummary(
        model_calls=len(records),
        input_tokens=sum(r.input_tokens for r in records),
        output_tokens=sum(r.output_tokens for r in records),
        cost_micro_usd=sum(priced) if priced else None,
    )


def _totals(results: list[CaseResult]) -> UsageTotals | None:
    usages = [r.usage for r in results if r.usage is not None]
    if not usages:
        return None
    priced = [u.cost_micro_usd for u in usages if u.cost_micro_usd is not None]
    n = len(usages)
    return UsageTotals(
        cases=n,
        model_calls_per_case=sum(u.model_calls for u in usages) / n,
        tokens_per_case=sum(u.input_tokens + u.output_tokens for u in usages) / n,
        cost_micro_usd_per_case=(sum(priced) / len(priced)) if priced else None,
    )


async def run_case(case: EvalCase) -> tuple[CaseResult, RunArtifacts]:
    registry = SpecialtyRegistry.from_file()
    lines, facts_a = _facts_json(case.document)
    responders = {"FactsModelOutput": lambda request: facts_a} | specialist_responder(facts_a, DOC8)
    responders["SpecialistModelOutput:medication"] = _medication_reviewing(
        responders["SpecialistModelOutput:medication"]
    )
    # A multi-digit number: a lone digit is a label to the verifier ("type 2"), not a measurement it compares.
    numeric = next(
        ((n, f) for n, f in enumerate(case.document.facts, start=1) if re.search(r"\d{2,}", f.text)), None
    )
    plant = case.plant_unsupported_claim and numeric is not None
    if plant and numeric is not None:
        for key in ("SpecialistModelOutput:general", "SpecialistModelOutput:medication"):
            responders[key] = _planting(responders[key], f"f_{DOC8}_{numeric[0]}", numeric[1].text)
    first = await make_rig(
        responders=responders,
        pdf=make_pdf(["\n".join(lines)]),
        registry=registry,
        enabled=tuple(registry.enabled_ids()),
        concern=case.concern,
        age_years=case.age,
        sex=case.sex,
    )
    await drive(first)
    first_results = _results(first, "case_analysis")
    planted = [
        f"cl_{r.specialist}_{PLANT_ID}"
        for r in first_results.reports
        if any(f.id == PLANT_ID for f in r.findings)
    ]

    second_results: RunResults | None = None
    if case.second_opinion is not None:
        lines_b, facts_b = _facts_json(case.second_opinion)
        second = await second_opinion_rig(
            first,
            pdf=make_pdf(["\n".join(lines_b)]),
            responders={"FactsModelOutput": lambda request: facts_b} | specialist_responder(facts_b, DOC_B8),
            registry=registry,
            enabled=tuple(registry.enabled_ids()),
        )
        await drive(second)
        second_results = _results(second, "second_opinion")

    reading = OrchestrationPolicy.from_file().reading
    run = RunArtifacts(
        first=first_results,
        prompts=_prompts(first),
        expect=case.expect,
        max_grade=reading.max_grade,
        max_section_grade=reading.max_section_grade,
        planted=planted if plant else [],
        planted_marker=PLANT_MARKER,
        second=second_results,
        doc_facts=list(case.document.facts),
    )
    status = (await first.service.finish(first.run_id)).status
    result = CaseResult(
        case_id=case.id,
        medication_heavy=case.medication_heavy,
        run_status=status,
        specialists_selected=[r.specialist for r in first_results.reports],
        metrics=all_metrics(run),
        usage=_usage(first.usage.records),
    )
    return result, run


async def run_all(cases: list[EvalCase] | None = None) -> EvaluationReport:
    results = [(await run_case(c))[0] for c in (cases if cases is not None else load_cases())]
    names = sorted({m.name for r in results for m in r.metrics})
    summary = []
    for name in names:
        measured = [m for r in results for m in r.metrics if m.name == name and m.denominator > 0]
        num, den = sum(m.numerator for m in measured), sum(m.denominator for m in measured)
        summary.append(
            MetricSummary(
                name=name,
                numerator=num,
                denominator=den,
                score=None if den == 0 else num / den,
                cases_measured=len(measured),
            )
        )
    return EvaluationReport(
        limitations=LIMITATIONS, cases=results, summary=summary, usage_totals=_totals(results)
    )
