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
# Untrusted "what I signed" claims sent by the 05 workflow. They never take part in authentication; on a
# mismatch they let the log say WHICH input differed (body, path, secret) instead of only "mismatch".
SIGNER_HEADER = "X-Advisorai-Signer"
SIGNED_PATH_HEADER = "X-Advisorai-Signed-Path"
SIGNED_BODY_HEADER = "X-Advisorai-Signed-Body-Sha256"
KEY_ID_HEADER = "X-Advisorai-Key-Id"


def sign(secret: bytes, method: str, path: str, body: bytes, timestamp: int | None = None) -> tuple[str, str]:
    """(timestamp, signature) for an outgoing request."""
    ts = str(int(time.time()) if timestamp is None else timestamp)
    return ts, _mac(secret, ts, method, path, body)


def _mac(secret: bytes, ts: str, method: str, path: str, body: bytes) -> str:
    material = f"{ts}.{method.upper()}.{path}.{hashlib.sha256(body).hexdigest()}".encode()
    return hmac.new(secret, material, hashlib.sha256).hexdigest()


def key_id(secret: bytes) -> str:
    """Public fingerprint of the secret (8 hex of HMAC(secret, label)); equal ids mean equal secrets and
    reveal nothing usable. Both sides compute it, so a copy-paste difference shows up as differing ids."""
    return hmac.new(secret, b"advisorai-key-id", hashlib.sha256).hexdigest()[:8]


def explain_mismatch(
    secret: bytes,
    path: str,
    body: bytes,
    claimed_path: str | None,
    claimed_body_sha256: str | None,
    claimed_key_id: str | None,
) -> str:
    """Why a `signature_mismatch` happened, from the signer's own claims (diagnostic only).

    `body_changed` the bytes received are not the bytes the signer hashed (an HTTP node re-serialised or
    replaced the body); `path_changed` the URL path differs from the signed one; `secret_differs` the signer
    holds another secret; `signer_inputs_match` path, body and secret agree, so the timestamp header or the
    signing string itself differs; `no_signer_claims` an older workflow that sends no claims."""
    if not (claimed_path or claimed_body_sha256 or claimed_key_id):
        return "no_signer_claims"
    if claimed_body_sha256 and claimed_body_sha256 != hashlib.sha256(body).hexdigest():
        return "body_changed"
    if claimed_path and claimed_path != path:
        return "path_changed"
    if claimed_key_id and claimed_key_id != key_id(secret):
        return "secret_differs"
    return "signer_inputs_match"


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
