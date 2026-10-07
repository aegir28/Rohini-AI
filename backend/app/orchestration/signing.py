"""HMAC signing for the backend <-> n8n channel (both directions).

Signature = HMAC-SHA256(secret, "<timestamp>.<METHOD>.<path>.<sha256(body)>"), hex. The timestamp is checked
against a clock-skew window (replay limit); the body hash binds the signature to exactly one payload. The
secret is a deployment secret on both sides; it is never logged, and a wrong signature reveals nothing.
"""

import hashlib
import hmac
import time

TIMESTAMP_HEADER = "X-Advisorai-Timestamp"
SIGNATURE_HEADER = "X-Advisorai-Signature"


def sign(secret: bytes, method: str, path: str, body: bytes, timestamp: int | None = None) -> tuple[str, str]:
    """(timestamp, signature) for an outgoing request."""
    ts = str(int(time.time()) if timestamp is None else timestamp)
    return ts, _mac(secret, ts, method, path, body)


def _mac(secret: bytes, ts: str, method: str, path: str, body: bytes) -> str:
    material = f"{ts}.{method.upper()}.{path}.{hashlib.sha256(body).hexdigest()}".encode()
    return hmac.new(secret, material, hashlib.sha256).hexdigest()


def check(
    secret: bytes,
    method: str,
    path: str,
    body: bytes,
    timestamp: str | None,
    signature: str | None,
    *,
    max_skew_seconds: int,
    now: float | None = None,
) -> tuple[str | None, int | None]:
    """(failure reason, clock skew in seconds) or (None, skew) when the request is authentic.

    The reasons are fixed codes for the server log (never returned to the caller, who only ever sees "Invalid
    signature"): `missing_timestamp`, `missing_signature`, `timestamp_not_seconds`, `timestamp_outside_window`,
    `signature_mismatch`. The skew is `now - timestamp`, so a stale pre-signed request is told apart from a wrong one."""
    if not timestamp:
        return "missing_timestamp", None
    if not signature:
        return "missing_signature", None
    if not timestamp.isdigit():
        return "timestamp_not_seconds", None
    skew = int((time.time() if now is None else now) - int(timestamp))
    if abs(skew) > max_skew_seconds:
        return "timestamp_outside_window", skew
    if not hmac.compare_digest(_mac(secret, timestamp, method, path, body), signature):
        return "signature_mismatch", skew
    return None, skew


def verify(
    secret: bytes,
    method: str,
    path: str,
    body: bytes,
    timestamp: str | None,
    signature: str | None,
    *,
    max_skew_seconds: int,
    now: float | None = None,
) -> bool:
    reason, _ = check(
        secret, method, path, body, timestamp, signature, max_skew_seconds=max_skew_seconds, now=now
    )
    return reason is None
