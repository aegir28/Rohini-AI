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


Currency = Literal["INR", "USD"]


class PackPrices(WireModel):
    # The pack's own fixed price in each currency, in minor units (paise, cents). Never converted by a rate.
    INR: Annotated[int, Field(ge=1)]
    USD: Annotated[int, Field(ge=1)]


class PackOut(WireModel):
    # One credit pack on sale. Read from the database (credit_settings.packs); nothing about it is hard-coded.
    id: str
    credits: Annotated[int, Field(ge=1)]
    label: str
    prices: PackPrices


class PlayProduct(WireModel):
    # Which Google Play product sells which pack (from credit_settings.play_products). No price: Play shows
    # its own.
    pack_id: str
    product_id: str
    credits: Annotated[int, Field(ge=1)]


class PlayInfo(WireModel):
    # Present only when Google Play Billing is switched on. `account_id` is the obfuscated account id the
    # app attaches to
    # every purchase (a hash of the user id); the server checks it again when the purchase is confirmed.
    account_id: str
    products: list[PlayProduct]


class CreditsSummary(WireModel):
    # Never negative: after a refund the account may owe credits, which the person sees as 0.
    balance: Annotated[int, Field(ge=0)]
    # False when payments are switched off or not set up: the buy button is hidden, nothing else changes.
    can_buy: bool
    # The packs on sale with their prices (listed even when buying is off, so a screen can show them).
    packs: list[PackOut] = Field(default_factory=list)
    recent: list[CreditEntry] = Field(default_factory=list)
    play: PlayInfo | None = None  # absent unless Google Play Billing is on


class NewOrder(WireModel):
    pack_id: Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{1,30}$")]
    currency: Currency


class OrderOut(WireModel):
    # Everything Razorpay Checkout needs in the browser. The key id is public; the secret stays on the server.
    order_id: str
    key_id: str
    amount_minor: Annotated[int, Field(ge=1)]  # paise for INR, cents for USD
    currency: Currency
    quantity: Annotated[int, Field(ge=1)]


class ConfirmPayment(WireModel):
    razorpay_order_id: Opaque
    razorpay_payment_id: Opaque
    razorpay_signature: Annotated[
        str, StringConstraints(min_length=16, max_length=128, pattern=r"^[A-Fa-f0-9]+$")
    ]


class ConfirmPlayPurchase(WireModel):
    product_id: Annotated[str, StringConstraints(pattern=r"^[a-z0-9_]{3,60}$")]
    purchase_token: Annotated[
        str, StringConstraints(min_length=10, max_length=2000, pattern=r"^[A-Za-z0-9_.:=+/-]+$")
    ]


class PlayConfirmed(WireModel):
    # credited: reports were added now; already_credited: an earlier call added them; pending: Google has not
    # completed the payment (nothing added yet); cancelled: the purchase was cancelled (nothing added).
    status: Literal["credited", "already_credited", "pending", "cancelled"]
    balance: Annotated[int, Field(ge=0)]
    added: Annotated[int, Field(ge=0)]
    consumed: bool


class VoidedCheck(WireModel):
    checked: int
    reports_taken_back: int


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
