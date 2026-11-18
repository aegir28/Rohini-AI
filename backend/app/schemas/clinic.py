"""The wire contract of the clinic workspace: what a clinic's own members see, and what a patient sends.
Optional means ABSENT (never null)."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.schemas.common import Id, IsoDate, WireModel
from app.schemas.partners import Code, PartnerKind, SubscriptionStatus, SubscriptionTier


class ClinicSummary(WireModel):
    id: Id
    code: str
    label: str
    kind: PartnerKind
    subscription_tier: SubscriptionTier | None = None
    subscription_status: SubscriptionStatus
    monthly_price_inr: Annotated[int, Field(ge=0)] | None = None
    trial_ends_at: IsoDate | None = None
    # Whole days left on the one-time free trial; present only while the trial is running.
    trial_days_left: Annotated[int, Field(ge=0)] | None = None
    # Whether patients can send cases right now (switched on, and paid up or inside the trial).
    accepting: bool


class ClinicList(WireModel):
    clinics: list[ClinicSummary] = Field(default_factory=list)


class ClinicLookup(WireModel):
    label: str
    kind: PartnerKind
    city: str | None = None


UuidStr = Annotated[
    str,
    StringConstraints(
        pattern=r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
    ),
]


class SendToClinic(WireModel):
    code: Code
    case_id: UuidStr
    run_id: UuidStr
    # The patient's explicit consent to hand this case to the clinic (DPDP Act 2023).
    # Anything but true is refused.
    consent: Literal[True]
    # A name or phone ending the patient chooses to type, so reception can match the case to the person.
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] | None = None


class ClinicStats(WireModel):
    """The clinic's own numbers for the last 30 days. `estimated_minutes_saved` is an estimate (about two
    minutes of history-taking per case a doctor opened), never a measurement."""

    received: Annotated[int, Field(ge=0)]
    opened: Annotated[int, Field(ge=0)]
    estimated_minutes_saved: Annotated[int, Field(ge=0)]
    nearby_viewed: Annotated[int, Field(ge=0)]
    nearby_called: Annotated[int, Field(ge=0)]
    nearby_directions: Annotated[int, Field(ge=0)]
    nearby_booked: Annotated[int, Field(ge=0)]


class InboxItem(WireModel):
    id: Id
    received_at: IsoDate
    opened: bool
    last_opened_at: IsoDate | None = None
    # What the patient typed when they sent it, if anything; never read from their account.
    patient_label: str | None = None


class Inbox(WireModel):
    items: list[InboxItem] = Field(default_factory=list)


Email = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+$")
]


class AdminAddMember(WireModel):
    email: Email
