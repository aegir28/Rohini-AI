"""The wire contract of the partner/referral-code endpoints. Optional means ABSENT (never null)."""

import uuid
from typing import Annotated

from pydantic import Field, StringConstraints

from app.schemas.common import IsoDate, WireModel

Code = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=4, max_length=24, pattern=r"^[A-Za-z0-9]+$")
]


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
