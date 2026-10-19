"""The wire contract of the credits endpoints. Optional means ABSENT (never null)."""

import uuid
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.schemas.common import WireModel

Reason = Literal["signup", "purchase", "analysis", "refund", "admin_grant", "admin_adjust"]
Opaque = Annotated[str, StringConstraints(min_length=6, max_length=200, pattern=r"^[A-Za-z0-9_.:-]+$")]


class CreditEntry(WireModel):
    delta: int
    reason: Reason
    created_at: str


class CreditsSummary(WireModel):
    balance: Annotated[int, Field(ge=0)]
    # What one credit costs in rupees, and the most that can be bought in one go.
    price_inr: Annotated[int, Field(ge=1)]
    max_per_order: Annotated[int, Field(ge=1)]
    # False when payments are not set up: the buy button is hidden, nothing else changes.
    can_buy: bool
    recent: list[CreditEntry] = Field(default_factory=list)


class NewOrder(WireModel):
    quantity: Annotated[int, Field(ge=1, le=100)]


class OrderOut(WireModel):
    # Everything Razorpay Checkout needs in the browser. The key id is public; the secret stays on the server.
    order_id: str
    key_id: str
    amount_paise: Annotated[int, Field(ge=1)]
    currency: Literal["INR"]
    quantity: Annotated[int, Field(ge=1)]


class ConfirmPayment(WireModel):
    razorpay_order_id: Opaque
    razorpay_payment_id: Opaque
    razorpay_signature: Annotated[
        str, StringConstraints(min_length=16, max_length=128, pattern=r"^[A-Fa-f0-9]+$")
    ]


class Paid(WireModel):
    balance: Annotated[int, Field(ge=0)]
    added: Annotated[int, Field(ge=0)]


class AdminGrant(WireModel):
    account_id: Annotated[uuid.UUID, Field(strict=False)]
    credits: Annotated[int, Field(ge=-100, le=100)]
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]
    # One grant per reference: sending the same reference again changes nothing.
    reference: Opaque


class AdminBalance(WireModel):
    balance: int


class SignupCredits(WireModel):
    signup_credits: Annotated[int, Field(ge=0, le=100)]
