"""The API error contract (ADR 0002). Every error response from /api/v1 has this envelope.

    {"error": {"code": "CASE_NOT_FOUND", "message": "...", "request_id": "req_...", "details": {}}}

The envelope is part of API v1: a backward-incompatible change needs /api/v2 and an ADR.
`message` is safe to show a person; it never contains clinical content or user input.
`details` is machine-readable context and is `{}` when there is none.
"""

from enum import StrEnum
from typing import Annotated, Any

from pydantic import Field

from .common import WireModel


class ErrorCode(StrEnum):
    # Generic HTTP-level failures
    BAD_REQUEST = "BAD_REQUEST"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    UNAUTHENTICATED = "UNAUTHENTICATED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    METHOD_NOT_ALLOWED = "METHOD_NOT_ALLOWED"
    CONFLICT = "CONFLICT"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    HTTP_ERROR = "HTTP_ERROR"
    INTERNAL_ERROR = "INTERNAL_ERROR"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"
    # Domain failures (raised by routes once they exist)
    CASE_NOT_FOUND = "CASE_NOT_FOUND"
    RUN_NOT_FOUND = "RUN_NOT_FOUND"
    TRACE_ITEM_NOT_FOUND = "TRACE_ITEM_NOT_FOUND"
    PROFILE_NOT_FOUND = "PROFILE_NOT_FOUND"
    DOCUMENT_NOT_FOUND = "DOCUMENT_NOT_FOUND"
    DOCUMENT_LIMIT_REACHED = "DOCUMENT_LIMIT_REACHED"
    UPLOAD_NOT_RECEIVED = "UPLOAD_NOT_RECEIVED"
    STORAGE_UNAVAILABLE = "STORAGE_UNAVAILABLE"
    EVIDENCE_NOT_FOUND = "EVIDENCE_NOT_FOUND"
    EVIDENCE_REVIEW_INVALID = "EVIDENCE_REVIEW_INVALID"
    EVIDENCE_REVIEW_CONFLICT = "EVIDENCE_REVIEW_CONFLICT"
    PERSON_NOT_FOUND = "PERSON_NOT_FOUND"
    INSUFFICIENT_CREDITS = "INSUFFICIENT_CREDITS"
    PAYMENTS_UNAVAILABLE = "PAYMENTS_UNAVAILABLE"
    PAYMENTS_CURRENCY_UNAVAILABLE = "PAYMENTS_CURRENCY_UNAVAILABLE"
    PAYMENT_INVALID = "PAYMENT_INVALID"
    PERSON_LIMIT_REACHED = "PERSON_LIMIT_REACHED"
    PERSON_INCOMPLETE = "PERSON_INCOMPLETE"
    SHARE_LINK_NOT_READY = "SHARE_LINK_NOT_READY"
    PARTNER_CODE_INVALID = "PARTNER_CODE_INVALID"
    PARTNER_CODE_ALREADY_USED = "PARTNER_CODE_ALREADY_USED"
    # Launch safety (company/engineering/launch-safety-fixes.md): the kill switch and the invite-only gate.
    NEW_CASES_PAUSED = "NEW_CASES_PAUSED"
    NOT_INVITED = "NOT_INVITED"
    # The server's own red-flag screen found an urgent-help phrase in the new case's text (the client check
    # was skipped or missed it). The case is NOT created; details carry `red_flag` and `category` only.
    URGENT_HELP_NEEDED = "URGENT_HELP_NEEDED"
    # Rohini AI 2.0: one versioned consent per account. `details` carry the version the account must accept.
    CONSENT_REQUIRED = "CONSENT_REQUIRED"
    CONSENT_VERSION_MISMATCH = "CONSENT_VERSION_MISMATCH"
    # Rohini AI 2.0: server-enforced active profile (header `X-Profile-Id`).
    PROFILE_REQUIRED = "PROFILE_REQUIRED"
    PROFILE_NOT_ALLOWED = "PROFILE_NOT_ALLOWED"
    PROFILE_MISMATCH = "PROFILE_MISMATCH"


class ErrorBody(WireModel):
    # strict=False so a plain JSON string ("CASE_NOT_FOUND") validates as the enum.
    code: Annotated[ErrorCode, Field(strict=False)]
    message: str
    request_id: str
    details: dict[str, Any] = Field(default_factory=dict)


class ErrorEnvelope(WireModel):
    error: ErrorBody
