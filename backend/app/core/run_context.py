"""The run a piece of work belongs to, carried in a context variable so every log line can name it.

Set when a run is driven (the runner) or a stage endpoint is called (n8n); `-` outside a run."""

import logging
import uuid
from contextvars import ContextVar

_run_id: ContextVar[str | None] = ContextVar("run_id", default=None)


def bind_run(run_id: uuid.UUID | str) -> None:
    """Make `run_id` the current run for this task (and the tasks it starts)."""
    _run_id.set(str(run_id))


def current_run() -> str | None:
    return _run_id.get()


class RunIdFilter(logging.Filter):
    """Adds `run_id` to every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.run_id = _run_id.get() or "-"
        return True
