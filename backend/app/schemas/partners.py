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
    # A paid placement: ranks first in "near you" results. Set by the business side, never the partner.
    featured: bool = False


class AdminPartnerOut(WireModel):
    id: uuid.UUID
    code: str
    label: str
    bonus_credits: Annotated[int, Field(ge=0)]
    active: bool
    created_at: IsoDate
    # How many accounts have redeemed this code so far. A count only; no owner is ever named.
    redemptions: Annotated[int, Field(ge=0)]


class AdminPartnerList(WireModel):
    partners: list[AdminPartnerOut] = Field(default_factory=list)


class AdminPartnerSetActive(WireModel):
    active: bool


class NearbyPartner(WireModel):
    id: uuid.UUID
    code: str
    label: str
    kind: PartnerKind
    city: str | None = None
    specialty: str | None = None
    phone: str | None = None
    booking_url: str | None = None
    featured: bool
    distance_km: Annotated[float, Field(ge=0)]


class NearbyPartners(WireModel):
    partners: list[NearbyPartner] = Field(default_factory=list)


class RecordLead(WireModel):
    action: LeadAction


class AdminPartnerLeadCounts(WireModel):
    partner_id: uuid.UUID
    code: str
    label: str
    featured: bool
    viewed: Annotated[int, Field(ge=0)]
    called: Annotated[int, Field(ge=0)]
    directions: Annotated[int, Field(ge=0)]
    booked: Annotated[int, Field(ge=0)]


class AdminPartnerLeadsSummary(WireModel):
    leads: list[AdminPartnerLeadCounts] = Field(default_factory=list)
