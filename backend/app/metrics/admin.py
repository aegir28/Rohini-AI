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
from sqlalchemy.exc import DBAPIError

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


async def read_run_costs(database: Database, limit: int = 50) -> list[dict[str, Any]]:
    """Per run: calls, tokens, cost and latency (newest first). Numbers only."""
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        raw = (await connection.execute(text("select public.admin_run_costs(:n)"), {"n": limit})).scalar_one()
    return [dict(x) for x in raw]


async def read_run_health(database: Database, days: int = 7) -> dict[str, Any]:
    """Failed-run rate, p95 latency and cost per run over the last `days`. Numbers only."""
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        raw = (await connection.execute(text("select public.admin_run_health(:d)"), {"d": days})).scalar_one()
    return dict(raw)


def prometheus_text(health: dict[str, Any]) -> str:
    """Run-health numbers in Prometheus exposition format (a gauge each; absent values are left out)."""
    names = {
        "runs": ("advisorai_runs_window", "Finished runs in the window"),
        "failed": ("advisorai_runs_failed_window", "Failed runs in the window"),
        "failed_rate": ("advisorai_run_failed_rate", "Failed share of finished runs in the window"),
        "p50_seconds": ("advisorai_run_seconds_p50", "Median run duration, seconds"),
        "p95_seconds": ("advisorai_run_seconds_p95", "95th percentile run duration, seconds"),
        "avg_cost_micro_usd": ("advisorai_run_cost_micro_usd_avg", "Mean model cost per run, micro-USD"),
        "p95_cost_micro_usd": ("advisorai_run_cost_micro_usd_p95", "95th percentile cost per run, micro-USD"),
        "active": ("advisorai_runs_active", "Runs queued or running now"),
    }
    lines: list[str] = []
    for key, (metric, help_text) in names.items():
        value = health.get(key)
        if value is None:
            continue
        lines += [f"# HELP {metric} {help_text}", f"# TYPE {metric} gauge", f"{metric} {value}"]
    return "\n".join(lines) + "\n"


async def read_run_cost_by_stage(database: Database, run_id: uuid.UUID) -> list[dict[str, Any]]:
    """One run's cost per stage, most expensive first."""
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        raw = (
            await connection.execute(text("select public.admin_run_cost_by_stage(:r)"), {"r": run_id})
        ).scalar_one()
    return [dict(x) for x in raw]


# ── error reports and statistics (administrators only) ──────────────────────────────────────────────
async def add_error_report(
    database: Database,
    reporter: uuid.UUID,
    *,
    case_id: uuid.UUID | None,
    run_id: uuid.UUID | None,
    section: str | None,
    mistake: str,
    note: str | None,
) -> uuid.UUID:
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        new_id = (
            await connection.execute(
                text("select public.admin_add_error_report(:u, :c, :r, :s, :m, :n)"),
                {"u": reporter, "c": case_id, "r": run_id, "s": section, "m": mistake, "n": note},
            )
        ).scalar_one()
    return uuid.UUID(str(new_id))


async def list_error_reports(database: Database, limit: int = 50) -> list[dict[str, Any]]:
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        raw = (
            await connection.execute(text("select public.admin_list_error_reports(:n)"), {"n": limit})
        ).scalar_one()
    return [dict(x) for x in raw]


async def read_error_stats(database: Database, days: int = 30) -> dict[str, Any]:
    """Counts of every mistake type per day: what the quality checker corrected, and what was reported."""
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        raw = (
            await connection.execute(text("select public.admin_error_stats(:d)"), {"d": days})
        ).scalar_one()
    return dict(raw)


async def mark_error_report(
    database: Database, report_id: uuid.UUID, status: str, draft_case: str | None
) -> bool:
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        done = (
            await connection.execute(
                text("select public.admin_mark_error_report(:i, :s, :d)"),
                {"i": report_id, "s": status, "d": draft_case},
            )
        ).scalar_one()
    return bool(done)


# ── report downloads and the full analysis (administrators only) ──────────────────────────────────────
async def record_report_download(
    database: Database,
    user: uuid.UUID,
    case_id: uuid.UUID,
    *,
    run_id: uuid.UUID | None,
    version: int | None,
    kind: str,
) -> uuid.UUID:
    """One audit row: who downloaded which version of which case's report, and the kind. Raises
    `LookupError("case_not_found")` when a person logs a download of a case that is not theirs."""
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        try:
            new_id = (
                await connection.execute(
                    text("select public.record_report_download(:u, :c, :r, :v, :k)"),
                    {"u": user, "c": case_id, "r": run_id, "v": version, "k": kind},
                )
            ).scalar_one()
        except DBAPIError as exc:
            if "case_not_found" in str(exc):
                raise LookupError("case_not_found") from exc
            raise
    return uuid.UUID(str(new_id))


async def list_report_downloads(database: Database, limit: int = 50) -> list[dict[str, Any]]:
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        raw = (
            await connection.execute(text("select public.admin_list_report_downloads(:n)"), {"n": limit})
        ).scalar_one()
    return [dict(r) for r in raw]


async def read_run_artifacts(database: Database, run_id: uuid.UUID) -> list[dict[str, Any]]:
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        raw = (
            await connection.execute(text("select public.admin_run_artifacts(:r)"), {"r": run_id})
        ).scalar_one()
    return [dict(r) for r in raw]


# ── accuracy and clinical review (administrators only) ────────────────────────────────────────────────
async def set_registry_review(
    database: Database, registry: str, item: str, status: str, reviewer: uuid.UUID, note: str | None
) -> None:
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        await connection.execute(
            text("select public.admin_set_registry_review(:g, :i, :s, :u, :n)"),
            {"g": registry, "i": item, "s": status, "u": reviewer, "n": note},
        )


async def list_registry_reviews(database: Database, registry: str | None = None) -> list[dict[str, Any]]:
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        raw = (
            await connection.execute(text("select public.admin_list_registry_reviews(:g)"), {"g": registry})
        ).scalar_one()
    return [dict(x) for x in raw]


async def add_sample_rating(
    database: Database,
    rater: uuid.UUID,
    *,
    run_id: uuid.UUID,
    case_id: uuid.UUID | None,
    rating: str,
    comment: str | None,
) -> uuid.UUID:
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        new_id = (
            await connection.execute(
                text("select public.admin_add_sample_rating(:u, :r, :c, :g, :m)"),
                {"u": rater, "r": run_id, "c": case_id, "g": rating, "m": comment},
            )
        ).scalar_one()
    return uuid.UUID(str(new_id))


async def list_sample_ratings(database: Database, limit: int = 50) -> list[dict[str, Any]]:
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        raw = (
            await connection.execute(text("select public.admin_list_sample_ratings(:n)"), {"n": limit})
        ).scalar_one()
    return [dict(x) for x in raw]


async def mark_sample_rating(
    database: Database, rating_id: uuid.UUID, status: str, draft_case: str | None
) -> bool:
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        done = (
            await connection.execute(
                text("select public.admin_mark_sample_rating(:i, :s, :d)"),
                {"i": rating_id, "s": status, "d": draft_case},
            )
        ).scalar_one()
    return bool(done)


async def read_sample_queue(database: Database, limit: int = 5) -> list[dict[str, Any]]:
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        raw = (
            await connection.execute(text("select public.admin_sample_queue(:n)"), {"n": limit})
        ).scalar_one()
    return [dict(x) for x in raw]


async def read_accuracy_dashboard(database: Database, days: int = 90) -> dict[str, Any]:
    async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
        raw = (
            await connection.execute(text("select public.admin_accuracy_dashboard(:d)"), {"d": days})
        ).scalar_one()
    return dict(raw)
