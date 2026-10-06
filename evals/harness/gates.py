"""Regression gates: a metric must not fall below its recorded floor, and the call pattern must not grow.

The floors in `evals/gates.yaml` are a RATCHET, not a target: each is the last measured score (rounded down), so a
change that makes the pipeline worse on any metric fails the gate, and a change that improves one is expected to
raise the floor in the same commit. A floor below 1.0 is a documented gap, not an acceptable level. A metric that
is not applicable (nothing to measure) never passes a gate that requires it to be measured."""

from pathlib import Path
from typing import Annotated

import yaml
from pydantic import BaseModel, ConfigDict, Field

from .contracts import EvaluationReport

GATES_PATH = Path(__file__).resolve().parents[1] / "gates.yaml"


class Gates(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int
    min_cases: Annotated[int, Field(ge=1)]
    # metric name -> minimum score (0..1). Absent (n/a) fails unless listed in `not_applicable_ok`.
    floors: dict[str, Annotated[float, Field(ge=0, le=1)]]
    not_applicable_ok: list[str] = []
    # Upper bounds on the pipeline's call pattern (scripted provider: counts of calls and tokens, not price).
    max_model_calls_per_case: Annotated[float, Field(gt=0)]
    max_tokens_per_case: Annotated[float, Field(gt=0)]


def load_gates(path: Path = GATES_PATH) -> Gates:
    return Gates.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))


def check(report: EvaluationReport, gates: Gates) -> list[str]:
    """Violations, empty when every gate holds."""
    problems: list[str] = []
    if len(report.cases) < gates.min_cases:
        problems.append(f"only {len(report.cases)} cases ran (gate: at least {gates.min_cases})")
    by = {s.name: s for s in report.summary}
    for name, floor in sorted(gates.floors.items()):
        summary = by.get(name)
        if summary is None or summary.score is None:
            if name not in gates.not_applicable_ok:
                problems.append(f"{name}: not measured")
            continue
        if summary.score + 1e-9 < floor:
            problems.append(f"{name}: {summary.score:.3f} is below the floor {floor:.2f}")
    for name in sorted(by.keys() - gates.floors.keys()):
        problems.append(f"{name}: a metric with no gate (add a floor)")
    totals = report.usage_totals
    if totals is not None:
        if totals.model_calls_per_case > gates.max_model_calls_per_case:
            problems.append(
                f"model calls per case {totals.model_calls_per_case:.2f} exceed {gates.max_model_calls_per_case}"
            )
        if totals.tokens_per_case > gates.max_tokens_per_case:
            problems.append(
                f"tokens per case {totals.tokens_per_case:.0f} exceed {gates.max_tokens_per_case}"
            )
    return problems
