"""The wire contract of the partner/referral-code endpoints. Optional means ABSENT (never null)."""

import uuid
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.schemas.common import IsoDate, WireModel

Code = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=4, max_length=24, pattern=r"^[A-Za-z0-9]+$")
]
PartnerKind = Literal["hospital", "clinic", "lab", "doctor"]
LeadAction = Literal["viewed", "called", "directions", "booked"]
ReportReason = Literal["no_answer", "wrong_info", "closed", "other"]
# What a partner pays for: the AI pre-triage tools (Health Book, Doctor Share Link), never a per-patient fee.
SubscriptionTier = Literal["solo_doctor", "clinic", "hospital"]
SubscriptionStatus = Literal["trial", "active", "past_due", "cancelled"]
Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]


class RedeemCode(WireModel):
    code: Code


class PartnerOffer(WireModel):
    label: str
    bonus_credits: Annotated[int, Field(ge=0)]


class CodeChecked(WireModel):
    # Present only when the code is active and this account has never redeemed any code.
    offer: PartnerOffer | None = None


class CodeRedeemed(WireModel):
    label: str
    bonus_credits: Annotated[int, Field(ge=0)]
    balance: Annotated[int, Field(ge=0)]


class AdminPartnerCreate(WireModel):
    code: Code
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    bonus_credits: Annotated[int, Field(ge=0, le=20)] = 1
    kind: PartnerKind = "hospital"
    city: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] | None = None
    lat: Latitude | None = None
    lng: Longitude | None = None
    specialty: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] | None
    ) = None
    phone: Annotated[str, StringConstraints(strip_whitespace=True, min_length=7, max_length=20)] | None = None
    booking_url: Annotated[str, StringConstraints(max_length=500, pattern=r"^https://")] | None = None
    # Every new partner opens on its ONE free trial (30 days), on the tier it will likely pay for once
    # converted. Never billed, never featured, until admin_set_subscription moves it onto a paid, active
    # plan. A partner can never be put back on a trial afterwards.
    subscription_tier: SubscriptionTier = "solo_doctor"
    trial_days: Annotated[int, Field(ge=0, le=365)] = 30


class AdminPartnerOut(WireModel):
    id: uuid.UUID
    code: str
    label: str
    bonus_credits: Annotated[int, Field(ge=0)]
    active: bool
    created_at: IsoDate
    # How many accounts have redeemed this code so far. A count only; no owner is ever named.
    redemptions: Annotated[int, Field(ge=0)]
    subscription_tier: SubscriptionTier | None = None
    subscription_status: SubscriptionStatus
    # Present only once a tier has been priced — a trial carries no price.
    monthly_price_inr: Annotated[int, Field(ge=0)] | None = None
    trial_ends_at: IsoDate | None = None
    # A consequence of the tier and status (Hospital + active), never set directly: see
    # admin_partner_set_subscription.
    featured: bool
    # What needs a look: hidden by patient reports, phone not yet confirmed, reports in the last 30 days.
    hidden: bool
    phone_verified: bool
    recent_reports: Annotated[int, Field(ge=0)]


class AdminPartnerList(WireModel):
    partners: list[AdminPartnerOut] = Field(default_factory=list)


class AdminPartnerSetActive(WireModel):
    active: bool


class AdminPartnerSetLimits(WireModel):
    """A full replacement: a field left out clears that limit (no cap / never expires)."""

    max_redemptions: Annotated[int, Field(ge=1, le=1_000_000)] | None = None
    # ISO 8601 with a time zone, for example 2027-03-31T00:00:00Z.
    expires_at: (
        Annotated[
            str,
            StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:\d{2})$"),
        ]
        | None
    ) = None


class AdminPartnerSetSubscription(WireModel):
    subscription_tier: SubscriptionTier
    monthly_price_inr: Annotated[int, Field(ge=0)]
    # No "trial": the one free trial is spent when the partner is created, and cannot be granted again.
    subscription_status: Literal["active", "cancelled"] = "active"


class NearbyPartner(WireModel):
    id: uuid.UUID
    code: str
    label: str
    kind: PartnerKind
    city: str | None = None
    specialty: str | None = None
    phone: str | None = None
    booking_url: str | None = None
    # From the clinic's own profile (Visit Flow); absent until the clinic fills it in.
    address: str | None = None
    # No `featured` flag: near-you is ordered by distance only and nothing a patient sees depends on a paid
    # plan.
    distance_km: Annotated[float, Field(ge=0)]


class NearbyPartners(WireModel):
    partners: list[NearbyPartner] = Field(default_factory=list)


class RecordLead(WireModel):
    action: LeadAction


class ReportPartner(WireModel):
    reason: ReportReason


class AdminSetPhoneVerified(WireModel):
    verified: bool


class AdminPartnerLeadCounts(WireModel):
    """Usage evidence for the ROI dashboard a partner sees before they ever pay — never a billing figure:
    billing is the flat subscription alone, so none of these counts are ever invoiced."""

    partner_id: uuid.UUID
    code: str
    label: str
    featured: bool
    subscription_tier: SubscriptionTier | None = None
    subscription_status: SubscriptionStatus
    monthly_price_inr: Annotated[int, Field(ge=0)] | None = None
    viewed: Annotated[int, Field(ge=0)]
    called: Annotated[int, Field(ge=0)]
    directions: Annotated[int, Field(ge=0)]
    booked: Annotated[int, Field(ge=0)]


class AdminPartnerLeadsSummary(WireModel):
    leads: list[AdminPartnerLeadCounts] = Field(default_factory=list)
