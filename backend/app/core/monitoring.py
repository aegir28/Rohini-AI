"""Error visibility without personal data: structured error log fields and an optional error-tracker hook.

* `error_fields(...)`: one `key=value` string for the error log line: event, error type, where it happened
  (file, line, function; no message), the ROUTE TEMPLATE (never the raw path, which can hold a token or an
  id), the method, the release and the environment. The request id is added by the logging filter.
* `init_error_tracker(...)`: OFF unless `ADVISORAI_ERROR_TRACKER_DSN` is set AND the `sentry_sdk` package is
  installed (it is not a dependency of this repository; see company/engineering/abuse-and-monitoring.md). The
  DSN is Sentry-compatible. When on, every event passes through `scrub_event`, which removes request bodies,
  headers, cookies, query strings, the user, breadcrumbs and exception messages (a message can quote a
  row or a person's text); only the exception type, the stack frames and our own tags survive. The DSN is
  never logged.
"""

import logging
from collections.abc import Mapping
from typing import Any

from starlette.types import Scope

from app.core.logging import exception_summary

logger = logging.getLogger("advisorai.monitoring")

_reporter: Any = None  # the active tracker's capture function; None when the tracker is off

# Keys an event may keep at its top level. Everything else (request, user, extra, breadcrumbs, contexts with
# free text, modules, server_name) is dropped.
_KEEP = frozenset(
    {"event_id", "level", "platform", "timestamp", "release", "environment", "tags", "exception"}
)


def route_template(scope: Scope) -> str:
    """The matched route's template (`/api/v1/cases/{case_id}`), or `unmatched`. Never the raw path."""
    route = scope.get("route")
    template = getattr(route, "path", None)
    return template if isinstance(template, str) else "unmatched"


def error_fields(exc: BaseException, scope: Scope, *, release: str, environment: str) -> str:
    return (
        f"event=unhandled_error error_type={type(exc).__name__} route={route_template(scope)} "
        f"method={scope.get('method', '-')} release={release} env={environment} "
        f"where={exception_summary(exc, frames=3).split(' at ', 1)[-1]}"
    )


def scrub_event(event: dict[str, Any], hint: Mapping[str, Any] | None = None) -> dict[str, Any] | None:
    """The tracker's `before_send`: keep only the type, the frames and our own tags."""
    del hint
    clean = {k: v for k, v in event.items() if k in _KEEP}
    values = []
    for item in (clean.get("exception") or {}).get("values", []):
        frames = [
            {k: f[k] for k in ("filename", "function", "lineno", "module") if k in f}
            for f in (item.get("stacktrace") or {}).get("frames", [])
        ]
        values.append(
            {
                "type": item.get("type"),
                "value": "",  # the message is dropped on purpose
                "module": item.get("module"),
                "stacktrace": {"frames": frames},
            }
        )
    if "exception" in clean:
        clean["exception"] = {"values": values}
    tags = clean.get("tags")
    if isinstance(tags, dict):
        clean["tags"] = {k: v for k, v in tags.items() if k in ("route", "method", "error_type")}
    return clean


def init_error_tracker(dsn: str | None, *, release: str, environment: str) -> bool:
    """Start the tracker if (and only if) a DSN is configured and the SDK is installed. Never raises."""
    global _reporter
    _reporter = None
    if not dsn:
        return False
    try:
        import sentry_sdk
    except ImportError:
        logger.warning("error tracker DSN is set but sentry_sdk is not installed; tracker stays off")
        return False
    try:
        sentry_sdk.init(
            dsn=dsn,
            release=release,
            environment=environment,
            send_default_pii=False,
            max_request_body_size="never",
            include_local_variables=False,
            traces_sample_rate=0.0,
            before_send=scrub_event,
            before_breadcrumb=lambda *_: None,
        )
    except Exception as exc:  # broad on purpose: a tracker must never stop the app from starting
        logger.warning("error tracker failed to start (%s); tracker stays off", type(exc).__name__)
        return False

    def capture(exc: BaseException, tags: dict[str, str]) -> None:
        with sentry_sdk.new_scope() as tracker_scope:
            for key, value in tags.items():
                tracker_scope.set_tag(key, value)
            sentry_sdk.capture_exception(exc)

    _reporter = capture
    logger.info("error tracker on")
    return True


def report_exception(exc: BaseException, scope: Scope) -> None:
    """Hand an unhandled exception to the tracker, if one is on. Never raises."""
    if _reporter is None:
        return
    try:
        _reporter(
            exc,
            {
                "route": route_template(scope),
                "method": str(scope.get("method", "-")),
                "error_type": type(exc).__name__,
            },
        )
    except Exception as failure:  # broad on purpose: reporting can never turn into a second failure
        logger.warning("error tracker report failed (%s)", type(failure).__name__)


def set_reporter_for_tests(reporter: Any) -> None:
    global _reporter
    _reporter = reporter
