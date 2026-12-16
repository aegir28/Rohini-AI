"""Production monitoring of finished analyses: per run, the time per step, model calls, cost,
outcome, whether it timed out and whether the emergency banner was shown. NUMBERS AND FIXED
CODES ONLY: no patient text, no person or case id.

The database function `record_case_run_metrics` (migration 20261208000001) adds the total time,
the model calls and the cost from the usage ledger; this module sends the step times, the
outcome and the banner flag. A failed write is logged by type and never touches the run. The
table and the daily view are readable by the service role only."""

import json
import logging
import re
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from sqlalchemy import text

from app.db.database import Database, SystemOperation

log = logging.getLogger("advisorai.metrics.case")

_TIMEOUT = re.compile(r"time-?out|timed_out|deadline", re.I)
_CODE = re.compile(r"^[a-z][a-z0-9_.:-]{0,63}$")


@dataclass(frozen=True, slots=True)
class CaseRunMetrics:
    run_id: uuid.UUID
    step_ms: dict[str, int]
    outcome: str  # complete | partial | failed
    timed_out: bool
    failure_code: str | None
    banner_shown: bool


def build_metrics(
    run_id: uuid.UUID,
    stage_timings: Iterable[tuple[str, str, str, int]],
    status: str,
    failure_code: str | None,
    banner_shown: bool,
) -> CaseRunMetrics:
    """`stage_timings` are the service's (run, stage, status, ms) rows; only this run's are used.
    A stage that ran twice (a retry) counts its total time."""
    steps: dict[str, int] = {}
    timed_out = bool(failure_code and _TIMEOUT.search(failure_code))
    for rid, stage, stage_status, ms in stage_timings:
        if rid != str(run_id):
            continue
        steps[stage] = steps.get(stage, 0) + max(0, int(ms))
        timed_out = timed_out or bool(_TIMEOUT.search(stage_status))
    code = failure_code if failure_code and _CODE.match(failure_code.lower()) else None
    return CaseRunMetrics(
        run_id=run_id,
        step_ms=steps,
        outcome=status if status in {"complete", "partial", "failed"} else "failed",
        timed_out=timed_out,
        failure_code=code.lower() if code else None,
        banner_shown=banner_shown,
    )


def banner_in(case_report: dict[str, Any] | None) -> bool:
    """Whether the stored case report shows the emergency banner (the flag only, never its text)."""
    if not isinstance(case_report, dict):
        return False
    urgent = case_report.get("urgent") or (case_report.get("case_report") or {}).get("urgent")
    return bool(isinstance(urgent, dict) and urgent.get("show"))


async def record(database: Database, m: CaseRunMetrics) -> None:
    try:
        async with database.system_session(SystemOperation.ADMIN_METRICS) as connection:
            await connection.execute(
                text("select public.record_case_run_metrics(:r, cast(:s as jsonb), :o, :t, :c, :b)"),
                {
                    "r": m.run_id,
                    "s": json.dumps(m.step_ms),
                    "o": m.outcome,
                    "t": m.timed_out,
                    "c": m.failure_code,
                    "b": m.banner_shown,
                },
            )
    # broad on purpose: monitoring must never fail or delay a finished run; logged by type only
    except Exception as exc:
        log.warning("case_metrics_not_recorded run=%s error=%s", m.run_id, type(exc).__name__)
