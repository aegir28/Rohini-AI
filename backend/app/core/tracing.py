"""OpenTelemetry spans around the calls that matter (a run, a stage, a model call, a call to n8n), without
making OpenTelemetry a requirement.

`span(name, **attributes)` is a context manager. With `opentelemetry-api` installed it opens a real
span (exported when an SDK/exporter is configured, e.g. `OTEL_EXPORTER_OTLP_ENDPOINT`); without it, it does
nothing. Attributes are ids, codes and numbers only: never document text, names or tokens. The current run id
is attached to every span, which joins traces to logs and to `workflow_runs`."""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from app.core.run_context import current_run

_trace: Any
_tracer: Any
try:  # optional dependency
    from opentelemetry import trace as _trace

    _tracer = _trace.get_tracer("advisorai")
except ImportError:  # pragma: no cover - exercised where the package is absent
    _trace = None
    _tracer = None

_ALLOWED = (int, float, bool, str)


@contextmanager
def span(name: str, **attributes: Any) -> Iterator[None]:
    if _tracer is None:
        yield
        return
    with _tracer.start_as_current_span(name) as s:
        run = current_run()
        if run:
            s.set_attribute("advisorai.run_id", run)
        for key, value in attributes.items():
            if isinstance(value, _ALLOWED):
                s.set_attribute(f"advisorai.{key}", value)
        try:
            yield
        except BaseException as exc:
            s.set_attribute("advisorai.error", type(exc).__name__)
            raise


def tracing_available() -> bool:
    return _tracer is not None


def traceparent() -> str | None:
    """The W3C `traceparent` of the current span, handed to n8n so its executions join the same trace."""
    if _trace is None:
        return None
    ctx = _trace.get_current_span().get_span_context()
    if not ctx.is_valid:
        return None
    return f"00-{ctx.trace_id:032x}-{ctx.span_id:016x}-{int(ctx.trace_flags):02x}"
