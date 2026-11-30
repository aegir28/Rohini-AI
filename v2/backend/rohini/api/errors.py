"""Contract errors: {"error":{"code","message_key":"err_<code>","retry_after_s":null|int}}."""
from __future__ import annotations

import logging
import re

STATUS = {
    "unauthorized": 401, "forbidden_not_found": 404, "file_too_large": 413, "too_many_files": 413,
    "unsupported_type": 415, "unsafe_file": 422, "not_synthetic": 422, "budget_exhausted": 402,
    "rate_limited": 429, "case_not_ready": 409, "run_failed": 500, "validation": 422,
}


class ApiError(Exception):
    def __init__(self, code: str, retry_after_s: int | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.status = STATUS[code]
        self.retry_after_s = retry_after_s

    def body(self) -> dict:
        return {"error": {"code": self.code, "message_key": f"err_{self.code}", "retry_after_s": self.retry_after_s}}


_JWT = re.compile(r"eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]*")
_SHARE_PATH = re.compile(r"/share/[A-Za-z0-9_\-]{8,}")
_BEARER = re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/=-]+")


class ScrubFilter(logging.Filter):
    """Last line of defence: redact tokens from any log record. Code never logs patient text on purpose."""

    @staticmethod
    def _scrub(msg: str) -> str:
        return _SHARE_PATH.sub("/share/[token]", _BEARER.sub("Bearer [redacted]", _JWT.sub("[redacted-jwt]", msg)))

    def filter(self, record: logging.LogRecord) -> bool:
        args = record.args
        if record.name == "uvicorn.access" and isinstance(args, tuple) and len(args) == 5:
            # uvicorn's access formatter unpacks exactly (client, method, path, http_version, status): keep the shape
            record.args = tuple(self._scrub(a) if isinstance(a, str) else a for a in args)
            return True
        record.msg, record.args = self._scrub(record.getMessage()), ()
        return True


def install_scrubber() -> None:
    # also the server's own access/error loggers: they print raw paths (share tokens) and headers
    for name in ("rohini.api", "uvicorn", "uvicorn.access", "uvicorn.error"):
        lg = logging.getLogger(name)
        if not any(isinstance(f, ScrubFilter) for f in lg.filters):
            lg.addFilter(ScrubFilter())
