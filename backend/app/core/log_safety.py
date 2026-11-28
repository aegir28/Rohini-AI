"""Path hygiene for log lines (no imports from the rest of the app, so anything may use it)."""

import re

_UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
_TOKENISH = re.compile(r"^[A-Za-z0-9_~.=+-]{20,}$")


def safe_path(path: str) -> str:
    """A request path that is safe to log: no query string, and every id or token-like segment replaced.

    Share links put a secret in the path (`/api/v1/shared/{token}`); ids and tokens are never needed in a log
    line (the route says what was called), so a segment is replaced when it follows `shared`, is a UUID, or
    looks like a token (20 or more url-safe characters, or any long digit run)."""
    path = path.split("?", 1)[0].split("#", 1)[0]
    out: list[str] = []
    after_shared = False
    for segment in path.split("/"):
        if after_shared and segment:
            out.append("{token}")
            after_shared = False
            continue
        after_shared = segment == "shared"
        if _UUID.match(segment):
            out.append("{id}")
        elif _TOKENISH.match(segment) or (segment.isdigit() and len(segment) >= 8):
            out.append("{token}")
        else:
            out.append(segment)
    return "/".join(out)
