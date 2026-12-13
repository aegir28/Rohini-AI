"""The wire contract of the doctor brief and of finding doctors near a report.

Optional means ABSENT (never null)."""

import uuid
from typing import Annotated, Literal

from pydantic import Field

from app.schemas.appointments import DateStr, Slot
from app.schemas.common import WireModel
from app.schemas.partners import NearbyPartner

Lines = Annotated[list[str], Field(default_factory=list, max_length=12)]
# How well a doctor's specialty fits the report: the kind of specialist it suggests, a general physician
# (a sound first visit for anything), or another field.
DoctorMatch = Literal["best", "general", "other"]


class BriefVisit(WireModel):
    date: DateStr
    slot: Slot


class DoctorBrief(WireModel):
    """A short clinical summary of the patient's own records, for the clinic that confirmed their appointment.

    Built in plain code from the frozen case report (no model call). Other clinicians' and facilities'
    names are removed. Every list is short by design: the patient brings the full records to the visit."""

    schema_version: Literal["doctor_brief.v1"]
    # "54 y, Male, pregnant": age, sex and pregnancy from the person's profile. Never a name.
    patient: str | None = None
    visit: BriefVisit | None = None
    # True when the records carry a warning sign that may need prompt attention.
    urgent: bool
    warning_signs: Lines
    problems: Lines
    symptoms: Lines
    duration: str | None = None
    # Results outside the reference range: value, flag, range and date.
    abnormal_results: Lines
    normal_results_count: Annotated[int, Field(ge=0)]
    imaging: Lines
    # Medicines as written, with the 1-0-1 dosing pattern when the prescription gives it.
    medicines: Lines
    # Dated events: visits, procedures, advice, admissions.
    treatment_so_far: Lines
    tests_done: Lines
    # Tests that were advised but have no result in the records.
    tests_pending: Lines
    # Points where the records disagree, or a value that cannot be right as printed.
    flags: Lines
    # What the records do not cover (no prescription, no follow-up plan, ...).
    missing: Lines
    # What the patient most wants to ask, in their own voice.
    patient_questions: Lines
    # The kind of specialist the report suggested, and why.
    referred_for: str | None = None
    caveat: str
    words: Annotated[int, Field(ge=0)]


class MatchedDoctor(NearbyPartner):
    match: DoctorMatch


class DoctorsNearCase(WireModel):
    # The specialists the report suggests, as it names them (absent when it names none).
    suggested: list[str] = Field(default_factory=list)
    # The finished analysis to attach when booking; absent when the case has no finished report yet.
    run_id: uuid.UUID | None = None
    # A search around the person's location: the radius used. Absent for a search by city.
    radius_km: float | None = None
    # A search by city (the person did not share a location): the city. Distances are then not known (0).
    city: str | None = None
    doctors: list[MatchedDoctor] = Field(default_factory=list)


class PartnerCity(WireModel):
    city: str
    partners: Annotated[int, Field(ge=1)]


class PartnerCities(WireModel):
    cities: list[PartnerCity] = Field(default_factory=list)


__all__ = [
    "BriefVisit",
    "DoctorBrief",
    "DoctorMatch",
    "DoctorsNearCase",
    "MatchedDoctor",
    "PartnerCities",
    "PartnerCity",
]
