"""The wire contract of clinic billing: the owner's settings and invoices, and what a clinic's own members
see about
their plan. Money is whole paise (INR only). Optional means ABSENT (never null). No patient data exists
here."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.schemas.common import Id, IsoDate, WireModel
from app.schemas.partners import SubscriptionStatus

InvoiceStatus = Literal["issued", "paid", "void", "partially_refunded", "refunded"]
Paise = Annotated[int, Field(ge=0)]


class BillingSettings(WireModel):
    """Values, not code. The price is a PLACEHOLDER the founder confirms; the GST rate and SAC code are
    PLACEHOLDERS the
    accountant confirms. `tax_confirmed` is true only after that confirmation."""

    default_monthly_price_inr: Annotated[int, Field(ge=0, le=1_000_000)]
    gst_rate_bp: Annotated[int, Field(ge=0, le=5000)]
    sac_code: Annotated[str, StringConstraints(min_length=1, max_length=12, pattern=r"^[A-Za-z0-9_]+$")]
    invoice_prefix: Annotated[str, StringConstraints(pattern=r"^[A-Z0-9]{2,8}$")]
    grace_days: Annotated[int, Field(ge=0, le=60)]
    tax_confirmed: bool


class BillingSettingsOut(BillingSettings):
    # Whether a NEW Google Play subscription can be confirmed right now (switch on, product id and
    # Google access set).
    play_available: bool


class NewInvoice(WireModel):
    months: Annotated[int, Field(ge=1, le=12)] = 1
    buyer_name: Annotated[str, StringConstraints(min_length=1, max_length=200)] | None = None
    buyer_gstin: Annotated[str, StringConstraints(pattern=r"^[0-9A-Za-z]{15}$")] | None = None


class MarkPaid(WireModel):
    """A payment that arrived outside Google Play (bank transfer or UPI), for a manual invoice. `reference`
    is the bank or UPI reference: it makes
    the entry unique, so recording it twice changes nothing."""

    reference: Annotated[
        str, StringConstraints(min_length=3, max_length=120, pattern=r"^[A-Za-z0-9._/\- ]+$")
    ]


class RefundInvoice(WireModel):
    """A refund paid back by bank/UPI for a manual invoice. `reference` makes it unique (recording it twice
    changes nothing)."""

    reference: Annotated[
        str, StringConstraints(min_length=3, max_length=120, pattern=r"^[A-Za-z0-9._/\- ]+$")
    ]
    amount_paise: Annotated[int, Field(ge=1, le=100_000_000)]


class PlayConfirm(WireModel):
    product_id: Annotated[str, StringConstraints(pattern=r"^[a-z0-9_.-]{3,100}$")]
    purchase_token: Annotated[str, StringConstraints(min_length=10, max_length=4096)]


class PlayConfirmed(WireModel):
    subscription_status: SubscriptionStatus


class InvoiceOut(WireModel):
    id: Id
    partner_id: Id
    partner_code: str
    invoice_number: str
    period_months: Annotated[int, Field(ge=1, le=12)]
    base_amount_paise: Paise
    gst_rate_bp: Annotated[int, Field(ge=0)]
    gst_amount_paise: Paise
    total_paise: Paise
    currency: Literal["INR"]
    sac_code: str
    # False means "rate and SAC code are placeholders: accountant to confirm" (shown on the owner's list).
    tax_confirmed: bool
    buyer_name: str | None = None
    buyer_gstin: str | None = None
    status: InvoiceStatus
    created_at: IsoDate
    paid_at: IsoDate | None = None
    payment_provider: Literal["manual"] | None = None
    provider_payment_id: str | None = None
    refunded_paise: Paise


class InvoiceList(WireModel):
    invoices: list[InvoiceOut] = Field(default_factory=list)


class SweepResult(WireModel):
    moved_to_past_due: Annotated[int, Field(ge=0)]
    cancelled: Annotated[int, Field(ge=0)]


class ClinicInvoice(WireModel):
    id: Id
    invoice_number: str
    period_months: Annotated[int, Field(ge=1, le=12)]
    base_amount_paise: Paise
    gst_rate_bp: Annotated[int, Field(ge=0)]
    gst_amount_paise: Paise
    total_paise: Paise
    status: InvoiceStatus
    created_at: IsoDate
    paid_at: IsoDate | None = None


class ClinicBilling(WireModel):
    """What a clinic member sees about its own plan."""

    subscription_status: SubscriptionStatus
    trial_ends_at: IsoDate | None = None
    paid_through: IsoDate | None = None
    grace_ends_at: IsoDate | None = None
    grace_days: Annotated[int, Field(ge=0)]
    # Google Play: present only while a NEW subscription can be bought. The price is Google's, shown by
    # Play itself; none
    # is stored or sent here.
    play_product_id: str | None = None
    # The obfuscated account id the app attaches to the purchase (a hash of this clinic's id; it names
    # nobody).
    play_account_id: str | None = None
    # Google's own page to see, change or cancel a subscription.
    manage_url: str | None = None
    invoices: list[ClinicInvoice] = Field(default_factory=list)
