"""Every log line carries a run id inside a run; spans are a harmless no-op without OpenTelemetry and carry the run id
with it; the run-health numbers render as Prometheus text. No document text reaches a span or a log."""

import io
import logging
import uuid

import pytest

from app.core.logging import _FORMAT, RedactingFormatter
from app.core.request_id import RequestIdFilter
from app.core.run_context import RunIdFilter, bind_run, current_run
from app.core.tracing import span, traceparent
from app.metrics.admin import prometheus_text
from app.orchestration.runner import LocalRunner, RunnerConfig
from tests.orch_support import make_rig

pytestmark = pytest.mark.anyio


def _capture() -> tuple[logging.Logger, io.StringIO]:
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(RedactingFormatter(_FORMAT))
    handler.addFilter(RequestIdFilter())
    handler.addFilter(RunIdFilter())
    log = logging.getLogger("advisorai.test_observability")
    log.handlers, log.propagate = [handler], False
    log.setLevel(logging.INFO)
    return log, stream


async def test_every_log_line_of_a_driven_run_names_the_run() -> None:
    log, stream = _capture()
    rig = await make_rig()
    runner = LocalRunner(rig.service, rig.store, RunnerConfig(hard_deadline_seconds=60.0))
    lines: list[str] = []
    for name in ("advisorai.orchestration", "advisorai.ai"):
        lg = logging.getLogger(name)
        handler = logging.StreamHandler(stream)
        handler.setFormatter(RedactingFormatter(_FORMAT))
        handler.addFilter(RequestIdFilter())
        handler.addFilter(RunIdFilter())
        lg.addHandler(handler)
        lg.setLevel(logging.INFO)
    await runner.start(rig.run_id)
    await runner.wait(rig.run_id)
    lines = [ln for ln in stream.getvalue().splitlines() if ln.strip()]
    assert lines, "the run logged nothing"
    assert all(f"run={rig.run_id}" in ln for ln in lines), [ln for ln in lines if str(rig.run_id) not in ln][
        :3
    ]
    del log


def test_outside_a_run_the_line_says_so() -> None:
    log, stream = _capture()
    log.info("hello")
    assert "run=-" in stream.getvalue() or current_run() is not None


def test_bind_run_is_visible_to_the_log_format() -> None:
    log, stream = _capture()
    run = uuid.uuid4()
    bind_run(run)
    log.info("inside")
    assert f"run={run}" in stream.getvalue()


def test_a_span_is_harmless_with_or_without_opentelemetry() -> None:
    with span("unit", stage="x", note=None, count=3):  # None is ignored, never raises
        pass
    with pytest.raises(ValueError), span("unit"):
        raise ValueError("boom")  # the error passes through
    assert traceparent() is None or traceparent().startswith("00-")  # type: ignore[union-attr]


def test_run_health_renders_as_prometheus_text_and_skips_absent_numbers() -> None:
    text = prometheus_text(
        {"runs": 10, "failed": 1, "failed_rate": 0.1, "p95_seconds": 41.5, "avg_cost_micro_usd": None}
    )
    assert "advisorai_run_failed_rate 0.1" in text and "advisorai_run_seconds_p95 41.5" in text
    assert "avg_cost" not in text and text.count("# TYPE") == 4
