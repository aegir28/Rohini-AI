"""The wire contract of appointment requests and of applying to register a clinic. Optional means ABSENT
(never null).

An appointment is a REQUEST for a day and a part of the day: the clinic confirms or declines it, and the
patient sees the
answer. Nothing here carries a patient's identity to a clinic: only a label the patient chose to type."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.schemas.clinic import UuidStr
from app.schemas.common import Id, IsoDate, WireModel
from app.schemas.partners import Code, PartnerKind

Slot = Literal["morning", "afternoon", "evening"]
# "expired" is derived: a request nobody answered before its day passed.
AppointmentStatus = Literal["requested", "confirmed", "declined", "cancelled", "expired"]
DateStr = Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}$")]
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\+?[0-9][0-9 -]{6,19}$")]


class RequestAppointment(WireModel):
    code: Code
    date: DateStr
    slot: Slot
    # The patient's explicit consent to share the label (and the case, if one is attached) with the clinic.
    consent: Literal[True]
    # A name or phone ending the patient chooses to type, so reception can recognise them.
    label: Label | None = None
    # Optionally one of the patient's own finished cases; both ids or neither.
    case_id: UuidStr | None = None
    run_id: UuidStr | None = None


class AppointmentCreated(WireModel):
    id: Id


class AppointmentItem(WireModel):
    id: Id
    clinic_label: str
    clinic_phone: str | None = None
    date: DateStr
    slot: Slot
    status: AppointmentStatus
    # The clinic's own words when it answered (for example "Come at 10:30"), if it wrote any.
    reply: str | None = None
    created_at: IsoDate


class AppointmentList(WireModel):
    items: list[AppointmentItem] = Field(default_factory=list)


class ClinicAppointmentItem(WireModel):
    id: Id
    date: DateStr
    slot: Slot
    patient_label: str | None = None
    # True the first time this account has contacted the clinic (no earlier request or case).
    is_new_patient: bool
    status: AppointmentStatus
    reply: str | None = None
    # The case the patient attached, openable from the inbox; absent when they sent none.
    link_id: Id | None = None
    created_at: IsoDate


class ClinicAppointmentList(WireModel):
    items: list[ClinicAppointmentItem] = Field(default_factory=list)


class DecideAppointment(WireModel):
    status: Literal["confirmed", "declined"]
    reply: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)] | None = (
        None
    )


class ApplyToJoin(WireModel):
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    kind: PartnerKind
    city: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
    phone: Phone
    # The doctor's or the hospital's registration number, checked by a person before anything is listed.
    registration_no: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=60)] | None
    ) = None


class ApplicationCreated(WireModel):
    id: Id


class ApplicationStatus(WireModel):
    id: Id
    label: str
    status: Literal["pending", "approved", "rejected"]
    created_at: IsoDate


class ApplicationState(WireModel):
    # Absent until this account has applied.
    application: ApplicationStatus | None = None


Latitude = Annotated[float, Field(ge=-90, le=90)]
Longitude = Annotated[float, Field(ge=-180, le=180)]


class AdminApplicationOut(WireModel):
    id: Id
    label: str
    kind: PartnerKind
    city: str
    phone: str
    registration_no: str | None = None
    status: Literal["pending", "approved", "rejected"]
    # Shown to the administrator only, so the person can be reached; never returned to a clinic or a patient.
    applicant_email: str | None = None
    created_at: IsoDate


class AdminApplicationList(WireModel):
    applications: list[AdminApplicationOut] = Field(default_factory=list)


class AdminDecideApplication(WireModel):
    approve: bool
    # Approving only: the code printed on the clinic's sign (made from its name when absent), where it is
    # on the map, and that its phone answered when the administrator called it. A clinic without a
    # location is not shown in "near you".
    code: Code | None = None
    lat: Latitude | None = None
    lng: Longitude | None = None
    phone_verified: bool = False


class AdminDecided(WireModel):
    # The new partner's id when approved; absent when rejected.
    partner_id: Id | None = None


class AdminSetLocation(WireModel):
    lat: Latitude
    lng: Longitude


__all__ = [
    "AdminApplicationList",
    "AdminApplicationOut",
    "AdminDecideApplication",
    "AdminDecided",
    "AdminSetLocation",
    "ApplicationCreated",
    "ApplicationState",
    "ApplicationStatus",
    "ApplyToJoin",
    "AppointmentCreated",
    "AppointmentItem",
    "AppointmentList",
    "ClinicAppointmentItem",
    "ClinicAppointmentList",
    "DecideAppointment",
    "RequestAppointment",
]
