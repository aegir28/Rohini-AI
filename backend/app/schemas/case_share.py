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
