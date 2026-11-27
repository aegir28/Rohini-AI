"""The wire contract of Visit Flow v2: clock slots, bookings, notices, clinic roles and the owner's booking-
health view.

Full description for the frontend: company/engineering/visit-flow-api.md. Optional means ABSENT (never
null).

Rules this contract carries: a booking is a REQUEST for one specific slot that the clinic decides; no
payment; no commission; a notice never carries a name or anything about health; the patient chooses
separately whether the clinic receives the brief and the contact details, and until when."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.schemas.clinic import UuidStr
from app.schemas.common import Id, IsoDate, WireModel
from app.schemas.partners import Code

# The consent text the patient saw. The server accepts only the current version so a stale screen cannot
# record consent to
# wording that has changed.
CONSENT_VERSION = "vf2.1"

VisitStatus = Literal[
    "requested",
    "confirmed",
    "declined",
    "proposed_other_time",
    "cancelled_by_patient",
    "cancelled_by_clinic",
    "expired",
    "completed",
    "no_show",
]
ClinicRole = Literal["owner", "doctor", "staff"]
Sex = Literal["female", "male", "other"]
BookedFor = Literal["self", "someone_else"]
NoticeType = Literal[
    "new_request",
    "confirmed",
    "declined",
    "proposed_other_time",
    "proposal_accepted",
    "proposal_declined",
    "cancelled_by_patient",
    "cancelled_by_clinic",
    "expired",
    "share_revoked",
    "rescheduled",
]
# An ISO 8601 date-time WITH an offset, for example 2026-12-01T10:30:00+05:30 (a "Z" is accepted too).
IsoDateTime = Annotated[
    str,
    StringConstraints(
        pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?(Z|[+-]\d{2}:\d{2})$", max_length=40
    ),
]
DateStr = Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}$")]
HHMM = Annotated[str, StringConstraints(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9][0-9 -]{6,19}$")]
Note = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Email = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, to_lower=True, max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    ),
]


# ── slots ───────────────────────────────────────────────────────────────────────────────────────
class SlotItem(WireModel):
    start: IsoDateTime
    end: IsoDateTime


class SlotList(WireModel):
    timezone: Literal["Asia/Kolkata"] = "Asia/Kolkata"
    slots: list[SlotItem] = Field(default_factory=list)


class ClinicSlotItem(WireModel):
    start: IsoDateTime
    end: IsoDateTime
    held: Annotated[int, Field(ge=0)]
    capacity: Annotated[int, Field(ge=1)]


class ClinicSlotList(WireModel):
    timezone: Literal["Asia/Kolkata"] = "Asia/Kolkata"
    slots: list[ClinicSlotItem] = Field(default_factory=list)


# ── a booking request ───────────────────────────────────────────────────────────────────────────
class PatientDetails(WireModel):
    """Stored WITH the request and deleted with it; never in the case. Contact is optional."""

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    age: Annotated[int, Field(ge=0, le=120)]
    sex: Sex
    booked_for: BookedFor = "self"
    contact: Phone | None = None


class ShareChoice(WireModel):
    """What the patient chose to share, and for how long. Each item is its own yes or no."""

    brief: bool
    contact: bool
    # How long the clinic may keep access to the brief, in days (the patient chooses; the default is 30; at
    # most 60).
    days: Annotated[int, Field(ge=1, le=60)] = 30


class CreateBooking(WireModel):
    code: Code
    slot_start: IsoDateTime
    consent: Literal[True]
    consent_version: Annotated[str, StringConstraints(pattern=r"^[a-z0-9._-]{1,20}$")]
    share: ShareChoice
    patient: PatientDetails
    # One of the patient's own finished cases; both ids or neither. Needed when share.brief is true.
    case_id: UuidStr | None = None
    run_id: UuidStr | None = None


class BookingCreated(WireModel):
    id: Id


class BookingItem(WireModel):
    id: Id
    clinic_label: str
    # The clinic's phone, only once the booking is confirmed.
    clinic_phone: str | None = None
    slot_start: IsoDateTime
    slot_end: IsoDateTime
    # Set after the clinic proposed another time: the time the patient first asked for.
    requested_start: IsoDateTime | None = None
    status: VisitStatus
    reply: str | None = None
    # When a waiting request or proposal stops waiting.
    expires_at: IsoDateTime
    share_brief: bool
    share_contact: bool
    share_expires_at: IsoDateTime | None = None
    share_active: bool
    link_id: Id | None = None
    created_at: IsoDate
    # The clinic's code (the one on its QR sign), so "change time" opens the slot picker on the same clinic.
    clinic_code: str | None = None
    # The clinic's address, only once the booking is confirmed or done (from the clinic's own profile).
    clinic_address: str | None = None


class BookingList(WireModel):
    items: list[BookingItem] = Field(default_factory=list)


class RespondToProposal(WireModel):
    accept: bool


class RescheduleBody(WireModel):
    """Move a waiting or confirmed booking to another time at the SAME clinic. It becomes a new request."""

    slot_start: IsoDateTime


# ── shares the patient has made ─────────────────────────────────────────────────────────────────
class ShareItem(WireModel):
    link_id: Id
    clinic_label: str
    booking_id: Id | None = None
    booking_status: VisitStatus | None = None
    created_at: IsoDate
    expires_at: IsoDateTime
    revoked_at: IsoDateTime | None = None
    active: bool
    view_count: Annotated[int, Field(ge=0)]
    last_viewed_at: IsoDateTime | None = None


class ShareList(WireModel):
    items: list[ShareItem] = Field(default_factory=list)


class ShareRevoked(WireModel):
    revoked: Literal[True] = True
    booking_cancelled: bool
    booking_id: Id | None = None


# ── the clinic's side ───────────────────────────────────────────────────────────────────────────
class ClinicBookingItem(WireModel):
    id: Id
    status: VisitStatus
    slot_start: IsoDateTime
    slot_end: IsoDateTime
    requested_start: IsoDateTime | None = None
    is_new_patient: bool
    reply: str | None = None
    expires_at: IsoDateTime
    answered_at: IsoDateTime | None = None
    created_at: IsoDate
    # The patient's brief (a case link the clinic opens at /clinic/{partner_id}/{link_id}), only while it is
    # valid.
    link_id: Id | None = None
    # The patient-details block: present while the booking is alive or done, never after a decline, cancel or
    # expiry.
    patient_name: str | None = None
    patient_age: int | None = None
    patient_sex: Sex | None = None
    booked_for: BookedFor | None = None
    # Only if the patient chose to share it AND the booking is confirmed or done.
    patient_contact: str | None = None
    consent_version: str | None = None
    share_brief: bool
    share_contact: bool
    share_expires_at: IsoDateTime | None = None
    patient_blocked: bool


class ClinicBookingList(WireModel):
    items: list[ClinicBookingItem] = Field(default_factory=list)


class NoteBody(WireModel):
    note: Note | None = None


class ProposeBody(WireModel):
    slot_start: IsoDateTime
    note: Note | None = None


class AttendanceBody(WireModel):
    attendance: Literal["came", "no_show"]


class BlockBody(WireModel):
    blocked: bool


class BlockItem(WireModel):
    id: Id
    booking_id: Id | None = None
    patient_name: str | None = None
    blocked_at: IsoDate


class BlockList(WireModel):
    items: list[BlockItem] = Field(default_factory=list)


class BookingSettings(WireModel):
    slot_minutes: Literal[10, 15, 20, 30, 45, 60]
    capacity: Annotated[int, Field(ge=1, le=20)]
    horizon_days: Annotated[int, Field(ge=1, le=60)]
    min_notice_minutes: Annotated[int, Field(ge=0, le=10080)]
    # How long a request may wait for the clinic's answer, in hours (default 24, always capped by the slot
    # time).
    expiry_hours: Annotated[int, Field(ge=1, le=168)]
    timezone: Literal["Asia/Kolkata"] = "Asia/Kolkata"


class AvailabilityWindow(WireModel):
    weekday: Annotated[int, Field(ge=0, le=6)]  # 0 = Monday ... 6 = Sunday
    start: HHMM
    end: HHMM


class Availability(WireModel):
    windows: Annotated[list[AvailabilityWindow], Field(max_length=28)] = Field(default_factory=list)


class Closures(WireModel):
    days: list[DateStr] = Field(default_factory=list)


class SetClosure(WireModel):
    closed: bool


class ClosureSet(WireModel):
    # Waiting or confirmed bookings already on that day (they are NOT cancelled by closing the day).
    affected_bookings: Annotated[int, Field(ge=0)]


# ── members, roles, invites ─────────────────────────────────────────────────────────────────────
class MyRole(WireModel):
    partner_id: Id
    role: ClinicRole


class MyRoles(WireModel):
    roles: list[MyRole] = Field(default_factory=list)


class MemberItem(WireModel):
    user_id: Id
    email: str
    role: ClinicRole
    is_me: bool


class MemberList(WireModel):
    members: list[MemberItem] = Field(default_factory=list)


class CreateInvite(WireModel):
    email: Email
    role: ClinicRole


class InviteCreated(WireModel):
    id: Id


class InviteItem(WireModel):
    id: Id
    email: str
    role: ClinicRole
    created_at: IsoDate
    expires_at: IsoDateTime


class InviteList(WireModel):
    invites: list[InviteItem] = Field(default_factory=list)


class SetRole(WireModel):
    role: ClinicRole


class MyInvite(WireModel):
    id: Id
    clinic_label: str
    role: ClinicRole
    expires_at: IsoDateTime


class MyInvites(WireModel):
    invites: list[MyInvite] = Field(default_factory=list)


class RespondToInvite(WireModel):
    accept: bool


# ── notices (the in-app inbox) ──────────────────────────────────────────────────────────────────
class NoticeParams(WireModel):
    """What the app needs to write the notice in the patient's language: the clinic's name and the time (an
    instant). Never a patient name, never anything about health."""

    clinic: str | None = None
    at: IsoDateTime | None = None


class NoticeItem(WireModel):
    id: Id
    audience: Literal["patient", "clinic"]
    partner_id: Id | None = None
    type: NoticeType
    title: str
    body: str
    # Where tapping the notice goes: a path in the web app.
    deep_link: str
    created_at: IsoDateTime
    read: bool
    # Absent on notices written before params were stored; then the app shows the English `body`.
    params: NoticeParams | None = None


class NoticeList(WireModel):
    items: list[NoticeItem] = Field(default_factory=list)
    unread: Annotated[int, Field(ge=0)]


class UnreadCount(WireModel):
    count: Annotated[int, Field(ge=0)]


class MarkRead(WireModel):
    ids: Annotated[list[UuidStr], Field(min_length=1, max_length=100)]


class MarkedCount(WireModel):
    count: Annotated[int, Field(ge=0)]


# ── the owner's booking-health view ─────────────────────────────────────────────────────────────
class BookingHealthItem(WireModel):
    partner_id: Id
    clinic_label: str
    requests: Annotated[int, Field(ge=0)]
    answered_within_24h: Annotated[int, Field(ge=0)]
    unanswered: Annotated[int, Field(ge=0)]
    confirmed: Annotated[int, Field(ge=0)]
    declined: Annotated[int, Field(ge=0)]
    cancelled: Annotated[int, Field(ge=0)]
    expired: Annotated[int, Field(ge=0)]
    completed: Annotated[int, Field(ge=0)]
    no_show: Annotated[int, Field(ge=0)]


class BookingHealth(WireModel):
    days: Annotated[int, Field(ge=1, le=365)]
    clinics: list[BookingHealthItem] = Field(default_factory=list)


# ── the clinic's profile and the stored brief ───────────────────────────────────────────────────
_ProfileText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


class ClinicProfile(WireModel):
    """What a clinic says about itself. Free text the clinic types (the screen says not to put health
    details in it). Optional means absent; a PUT replaces the whole profile, so an absent field clears it."""

    speciality: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)] | None
    ) = None
    address: _ProfileText | None = None
    phone: Phone | None = None
    languages: Annotated[
        list[Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=30)]],
        Field(max_length=8),
    ] = Field(default_factory=list)
    description: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)] | None
    ) = None
