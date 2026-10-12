"""Operational metrics for the administrator: runs, model calls, latency, retries, errors, cost and
verification.

Every number is an aggregate counter returned by the database function `admin_metrics` (migration
20261012000001): no person, case or run id and no text can appear in it. Rates are derived here from those
counters; a rate with nothing to divide by is `None` (not applicable), never a made-up zero."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from pydantic import Field
from sqlalchemy import text

from app.db.database import Database, SystemOperation
from app.schemas.common import WireModel

Count = Annotated[int, Field(ge=0)]


class RunCounts(WireModel):
    total: Count
    complete: Count
    partial: Count
    failed: Count
    cancelled: Count
    in_progress: Count
    avg_duration_seconds: float | None = None
    # complete + partial over finished runs (cancelled and in-progress runs are not finished attempts).
    success_rate: float | None = None


class ModelUsageRow(WireModel):
    provider: str
    model: str
    calls: Count
    cost_micro_usd: Count


class DailyUsage(WireModel):
    day: str
    calls: Count
    cost_micro_usd: Count


class ModelCallMetrics(WireModel):
    calls: Count
    input_tokens: Count
    output_tokens: Count
    cost_micro_usd: Count
    unpriced_calls: Count
    cases_with_calls: Count
    cost_per_case_micro_usd: float | None = None
    avg_latency_ms: float | None = None
    p50_latency_ms: float | None = None
    p95_latency_ms: float | None = None
    retries: Count
    provider_errors: Count
    provider_error_rate: float | None = None
    by_model: list[ModelUsageRow]
    daily: list[DailyUsage]


class VerificationMetrics(WireModel):
    runs: Count
    claims_total: Count
    claims_supported: Count
    claims_partially_supported: Count
    claims_unclear: Count
    claims_contradicted: Count
    claims_insufficient: Count
    stage_failures: Count
    # Claims that did not survive as supported or partly supported (contradicted or insufficient) over all
    # claims.
    unsupported_claim_rate: float | None = None
    # Verification stages that failed over runs that reached verification (or failed in it).
    verification_failure_rate: float | None = None


class AdminMetrics(WireModel):
    schema_version: str = "admin_metrics.v1"
    since: str
    days: Annotated[int, Field(ge=1, le=366)]
    runs: RunCounts
    model_calls: ModelCallMetrics
    verification: VerificationMetrics


def _rate(num: int, den: int) -> float | None:
    return None if den == 0 else round(num / den, 4)


def _num(value: Any) -> float | None:
    return None if value is None else float(value)


def _present(**fields: Any) -> dict[str, Any]:
    """The wire contract omits a number that does not apply instead of sending null."""
    return {k: v for k, v in fields.items() if v is not None}


def build_metrics(raw: dict[str, Any], days: int) -> AdminMetrics:
    """Counters from the database function to the wire model, with the derived rates."""
    runs, calls, ver = raw["runs"], raw["model_calls"], raw["verification"]
    finished = runs["complete"] + runs["partial"] + runs["failed"]
    claims = (
        ver["claims_supported"]
        + ver["claims_partially_supported"]
        + ver["claims_unclear"]
        + ver["claims_contradicted"]
        + ver["claims_insufficient"]
    )
    return AdminMetrics(
        since=str(raw["since"]),
        days=days,
        runs=RunCounts(
            **{k: runs[k] for k in ("total", "complete", "partial", "failed", "cancelled", "in_progress")},
            **_present(
                avg_duration_seconds=_num(runs["avg_duration_seconds"]),
                success_rate=_rate(runs["complete"] + runs["partial"], finished),
            ),
        ),
        model_calls=ModelCallMetrics(
            calls=calls["calls"],
            input_tokens=calls["input_tokens"],
            output_tokens=calls["output_tokens"],
            cost_micro_usd=calls["cost_micro_usd"],
            unpriced_calls=calls["unpriced_calls"],
            cases_with_calls=calls["cases_with_calls"],
            **_present(
                cost_per_case_micro_usd=(
                    None
                    if calls["cases_with_calls"] == 0
                    else round(calls["cost_micro_usd"] / calls["cases_with_calls"], 1)
                ),
                avg_latency_ms=_num(calls["avg_latency_ms"]),
                p50_latency_ms=_num(calls["p50_latency_ms"]),
                p95_latency_ms=_num(calls["p95_latency_ms"]),
                provider_error_rate=_rate(calls["provider_errors"], calls["calls"]),
            ),
            retries=calls["retries"],
            provider_errors=calls["provider_errors"],
            by_model=[ModelUsageRow(**row) for row in calls["by_model"]],
            daily=[DailyUsage(**row) for row in calls["daily"]],
        ),
        verification=VerificationMetrics(
            runs=ver["runs"],
            claims_total=claims,
            claims_supported=ver["claims_supported"],
            claims_partially_supported=ver["claims_partially_supported"],
            claims_unclear=ver["claims_unclear"],
            claims_contradicted=ver["claims_contradicted"],
            claims_insufficient=ver["claims_insufficient"],
            stage_failures=ver["stage_failures"],
            **_present(
                unsupported_claim_rate=_rate(ver["claims_contradicted"] + ver["claims_insufficient"], claims),
                verification_failure_rate=_rate(ver["stage_failures"], ver["runs"] + ver["stage_failures"]),
            ),
        ),
    )


class PostgresMetricsReader:
    """Reads the aggregates on the SYSTEM path (EXECUTE on one SECURITY DEFINER function, no table
    privilege)."""

    def __init__(self, database: Database) -> None:
        self._database = database

    async def read(self, days: int) -> AdminMetrics:
        since = datetime.now(UTC) - timedelta(days=days)
        async with self._database.system_session(SystemOperation.ADMIN_METRICS) as connection:
            raw = (
                await connection.execute(
                    text("select public.admin_metrics(cast(:since as timestamptz))"), {"since": since}
                )
            ).scalar_one()
        return build_metrics(dict(raw), days)


async def read_run_diagnostics(database: Database, run_id: uuid.UUID) -> dict[str, Any]:
    """Steps, specialist outcomes and model-call counters of one run. Codes and numbers only."""
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        raw = (
            await connection.execute(text("select public.admin_run_diagnostics(:r)"), {"r": run_id})
        ).scalar_one()
    return dict(raw)
