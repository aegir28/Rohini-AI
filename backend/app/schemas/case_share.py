"""Doctor share links: a secure, no-login way to hand a finished review to a doctor.

`CreatedShareLink` carries the raw token exactly once (the moment it is made); nothing else on the wire ever
repeats it. `ShareLinkSummary` is what the owner sees in their own list: never the token, only its status.
Timestamps travel as ISO-8601 strings, like every other wire contract (ADR 0001); the API layer converts
the service's own `datetime` values with `.isoformat()`."""

from typing import Annotated, Any, Literal

from pydantic import Field

from .common import Id, IsoDate, NonEmpty, WireModel

ShareStatus = Literal["active", "expired", "revoked", "exhausted"]
FeedbackRating = Literal["accurate", "needs_correction", "not_useful"]


class CreateShareLinkInput(WireModel):
    run_id: Id
    # How long the link lives, in hours (1 to 1440, i.e. 60 days); the server clamps anything outside that.
    hours: Annotated[int, Field(ge=1, le=1440)] = 336
    max_views: Annotated[int, Field(ge=1, le=1000)] | None = None
    # The person's own private label ("Dr Mehta - cardiologist"); never shown to whoever opens the link.
    note: Annotated[str, Field(max_length=200)] | None = None


class CreatedShareLink(WireModel):
    id: Id
    token: NonEmpty
    expires_at: IsoDate


class ShareLinkSummary(WireModel):
    id: Id
    case_id: Id
    run_id: Id
    note: str | None = None
    created_at: IsoDate
    expires_at: IsoDate
    revoked_at: IsoDate | None = None
    max_views: int | None = None
    view_count: int
    last_viewed_at: IsoDate | None = None
    status: ShareStatus


class ShareLinkFeedback(WireModel):
    link_id: Id
    case_id: Id
    rating: FeedbackRating
    note: str | None = None
    created_at: IsoDate


class SubmitFeedbackInput(WireModel):
    rating: FeedbackRating
    note: Annotated[str, Field(max_length=500)] | None = None


class SharedCase(WireModel):
    """What a doctor sees when they open a share link: the same case-model report the person sees, and nothing
    about this app's internals. No owner id, no case id, no run id: a doctor never needs them."""

    case_report: dict[str, Any]


# ── Confirmed Case File v0 (behind ADVISORAI_CONFIRMED_CASE_FILE_ENABLED) ──────────
FactKind = Literal["medicine", "condition", "allergy", "result", "date"]
FactState = Literal["confirmed", "corrected", "not_sure"]


class CaseFact(WireModel):
    """One key fact, in the report's own words, and the doctor's answer so far (absent until they tap)."""

    key: Annotated[str, Field(pattern=r"^[a-z]{3,12}_[0-9a-f]{10}$")]
    kind: FactKind
    label: NonEmpty
    state: FactState | None = None
    correction: str | None = None


class CaseFacts(WireModel):
    facts: list[CaseFact]
    # True once the doctor has tapped "Looks right overall".
    overall: bool = False


class FactAnswerInput(WireModel):
    state: FactState
    # Required for "corrected" (a short typed value), refused for the other two.
    correction: Annotated[str, Field(max_length=200)] | None = None


class CorrectedFact(WireModel):
    key: str
    kind: FactKind
    label: NonEmpty
    correction: NonEmpty


class FactReviewSummary(WireModel):
    """What the patient sees on their own case: the doctor's review of the key facts. The AI text is never
    rewritten; a corrected value is listed beside the original, as "corrected by your doctor"."""

    reviewed_at: IsoDate
    confirmed: int
    corrected: int
    not_sure: int
    corrected_facts: list[CorrectedFact]
