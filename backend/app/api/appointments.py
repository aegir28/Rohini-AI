"""/appointments and the clinic's side of them: a patient asks a clinic for a day and a part of the day,
the clinic
confirms or declines inside the app. Also /clinic/apply: how a clinic asks to be registered (an
administrator approves).

Every route needs a signed-in account. A non-member is answered exactly like a clinic that does not exist:
a plain 404,
so nothing here confirms that a clinic or its requests are real."""

import uuid
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Header, Query, Request, Response, status

from app.api.dependencies import AppointmentServiceDep, ClinicServiceDep, DatabaseDep
from app.api.profile_scope import PROFILE_HEADER, require_case_in_profile, resolve_active_profile
from app.auth.dependencies import CurrentUser, CurrentUserDep
from app.core.errors import AppError
from app.schemas.appointments import (
    ApplicationCreated,
    ApplicationState,
    ApplyToJoin,
    AppointmentCreated,
    AppointmentItem,
    AppointmentList,
    ClinicAppointmentItem,
    ClinicAppointmentList,
    ClinicSchedule,
    DecideAppointment,
    MarkAttendance,
    OpenSlots,
    RequestAppointment,
    SetSchedule,
)
from app.schemas.doctor_brief import DoctorBrief
from app.schemas.errors import ErrorCode
from app.schemas.partners import Code
from app.services.appointments import Application, ClinicAppointment, MyAppointment

router = APIRouter(tags=["appointments"])

_AUTH: dict[int | str, dict[str, Any]] = {401: {"description": "Missing, invalid or expired token."}}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "Not found."}}


def _not_found() -> AppError:
    return AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)


def _mine(r: MyAppointment) -> AppointmentItem:
    body: dict[str, Any] = {
        "id": str(r.id),
        "clinic_label": r.clinic_label,
        "date": r.preferred_date.isoformat(),
        "slot": r.slot,
        "status": r.status,
        "created_at": r.created_at.isoformat(),
    }
    if r.clinic_phone is not None:
        body["clinic_phone"] = r.clinic_phone
    if r.reply_note is not None:
        body["reply"] = r.reply_note
    return AppointmentItem.model_validate(body)


def _clinic_item(r: ClinicAppointment) -> ClinicAppointmentItem:
    body: dict[str, Any] = {
        "id": str(r.id),
        "date": r.preferred_date.isoformat(),
        "slot": r.slot,
        "is_new_patient": r.is_new_patient,
        "status": r.status,
        "created_at": r.created_at.isoformat(),
    }
    if r.patient_label is not None:
        body["patient_label"] = r.patient_label
    if r.reply_note is not None:
        body["reply"] = r.reply_note
    if r.link_id is not None:
        body["link_id"] = str(r.link_id)
    if r.attendance is not None:
        body["attendance"] = r.attendance
    return ClinicAppointmentItem.model_validate(body)


async def _require_member(user: CurrentUser, clinics: ClinicServiceDep, partner_id: uuid.UUID) -> None:
    if not any(c.id == partner_id for c in await clinics.my(user)):
        raise _not_found()


# ── the patient ─────────────────────────────────────────────────────────────────────────────────
@router.post(
    "/appointments",
    status_code=status.HTTP_201_CREATED,
    response_model=AppointmentCreated,
    operation_id="requestAppointment",
    summary="Ask a clinic for an appointment (a request: the clinic confirms or declines)",
    responses=_AUTH
    | _NOT_FOUND
    | {
        409: {
            "description": "Too many waiting requests, the case is not finished, or that part of the "
            "day is closed or full."
        },
        422: {"description": "The day is outside the next 30 days, or the part of the day is not valid."},
    },
)
async def request_appointment(
    body: RequestAppointment,
    request: Request,
    user: CurrentUserDep,
    appointments: AppointmentServiceDep,
    database: DatabaseDep,
    x_profile_id: Annotated[str | None, Header(alias=PROFILE_HEADER)] = None,
) -> AppointmentCreated:
    if body.case_id is not None:  # a case attached to the request must belong to the active profile
        profile = await resolve_active_profile(request, user, database, x_profile_id)
        await require_case_in_profile(database, user, uuid.UUID(body.case_id), profile)
    if (body.case_id is None) != (body.run_id is None):
        raise AppError(
            ErrorCode.VALIDATION_ERROR, "Send both the case and its run, or neither.", status_code=422
        )
    try:
        day = date.fromisoformat(body.date)
    except ValueError:
        raise AppError(ErrorCode.VALIDATION_ERROR, "That is not a valid day.", status_code=422) from None
    created = await appointments.request(
        user,
        code=body.code,
        day=day,
        slot=body.slot,
        label=body.label,
        case_id=uuid.UUID(body.case_id) if body.case_id else None,
        run_id=uuid.UUID(body.run_id) if body.run_id else None,
    )
    if created is None:
        raise _not_found()
    return AppointmentCreated(id=str(created))


@router.get(
    "/appointments",
    response_model=AppointmentList,
    response_model_exclude_none=True,
    operation_id="getMyAppointments",
    summary="This account's own appointment requests and the clinics' answers",
    responses=_AUTH,
)
async def my_appointments(user: CurrentUserDep, appointments: AppointmentServiceDep) -> AppointmentList:
    return AppointmentList(items=[_mine(r) for r in await appointments.mine(user)])


@router.post(
    "/appointments/{appointment_id}/cancel",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="cancelAppointment",
    summary="Cancel one of your own requests that is waiting or confirmed",
    responses=_AUTH | _NOT_FOUND,
)
async def cancel_appointment(
    appointment_id: uuid.UUID, user: CurrentUserDep, appointments: AppointmentServiceDep
) -> Response:
    if not await appointments.cancel(user, appointment_id):
        raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ── the clinic (members only) ───────────────────────────────────────────────────────────────────
@router.get(
    "/clinic/{partner_id}/appointments",
    response_model=ClinicAppointmentList,
    response_model_exclude_none=True,
    operation_id="getClinicAppointments",
    summary="Appointment requests for this clinic, waiting ones first (members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def clinic_appointments(
    partner_id: uuid.UUID,
    user: CurrentUserDep,
    clinics: ClinicServiceDep,
    appointments: AppointmentServiceDep,
) -> ClinicAppointmentList:
    await _require_member(user, clinics, partner_id)
    return ClinicAppointmentList(
        items=[_clinic_item(r) for r in await appointments.for_clinic(user, partner_id)]
    )


@router.post(
    "/clinic/{partner_id}/appointments/{appointment_id}/decision",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="decideClinicAppointment",
    summary="Confirm or decline a waiting appointment request (members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def decide(
    partner_id: uuid.UUID,
    appointment_id: uuid.UUID,
    body: DecideAppointment,
    user: CurrentUserDep,
    clinics: ClinicServiceDep,
    appointments: AppointmentServiceDep,
) -> Response:
    await _require_member(user, clinics, partner_id)
    if not await appointments.decide(user, partner_id, appointment_id, body.status, body.reply):
        raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/clinic/{partner_id}/appointments/{appointment_id}/brief",
    response_model=DoctorBrief,
    response_model_exclude_none=True,
    operation_id="getClinicAppointmentBrief",
    summary="The doctor brief of a confirmed appointment that carries a case (members only)",
    description=(
        "A short clinical summary of the records the patient attached: problems, symptoms, results outside "
        "the range, imaging, medicines, treatment so far, tests done and pending, points where the records "
        "disagree, what is missing and what the patient wants to ask. Built in plain code from the stored "
        "report (no model call); other clinicians' and facilities' names are removed. 404 until the "
        "appointment is confirmed, and once the patient takes the case back."
    ),
    responses=_AUTH | _NOT_FOUND,
)
async def appointment_brief(
    partner_id: uuid.UUID,
    appointment_id: uuid.UUID,
    user: CurrentUserDep,
    clinics: ClinicServiceDep,
    appointments: AppointmentServiceDep,
) -> DoctorBrief:
    await _require_member(user, clinics, partner_id)
    brief = await appointments.brief(user, partner_id, appointment_id)
    if brief is None:
        raise _not_found()
    # WireModel rejects an explicit null (ADR 0001): absent fields are left out.
    return DoctorBrief.model_validate({k: v for k, v in brief.items() if v is not None})


@router.post(
    "/clinic/{partner_id}/appointments/{appointment_id}/attendance",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="markClinicAppointmentAttendance",
    summary="Mark a confirmed appointment as came or did not come, once its day has come (members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def attendance(
    partner_id: uuid.UUID,
    appointment_id: uuid.UUID,
    body: MarkAttendance,
    user: CurrentUserDep,
    clinics: ClinicServiceDep,
    appointments: AppointmentServiceDep,
) -> Response:
    await _require_member(user, clinics, partner_id)
    if not await appointments.attendance(user, partner_id, appointment_id, body.attendance):
        raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ── the clinic's opening hours ──────────────────────────────────────────────────────────────────
@router.get(
    "/clinic/{partner_id}/schedule",
    response_model=ClinicSchedule,
    operation_id="getClinicSchedule",
    summary="When this clinic takes appointment requests (members only; no rows: open every day)",
    responses=_AUTH | _NOT_FOUND,
)
async def clinic_schedule(
    partner_id: uuid.UUID,
    user: CurrentUserDep,
    clinics: ClinicServiceDep,
    appointments: AppointmentServiceDep,
) -> ClinicSchedule:
    await _require_member(user, clinics, partner_id)
    rows = await appointments.schedule(user, partner_id)
    return ClinicSchedule.model_validate(
        {
            "rows": [{"weekday": w, "slot": s, "capacity": c} for w, s, c in rows],
            "custom": bool(rows),
        }
    )


@router.put(
    "/clinic/{partner_id}/schedule",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="setClinicSchedule",
    summary="Replace this clinic's opening hours; an empty list means open every day (members only)",
    responses=_AUTH | _NOT_FOUND,
)
async def set_clinic_schedule(
    partner_id: uuid.UUID,
    body: SetSchedule,
    user: CurrentUserDep,
    clinics: ClinicServiceDep,
    appointments: AppointmentServiceDep,
) -> Response:
    await _require_member(user, clinics, partner_id)
    rows = [r.model_dump() for r in body.rows]
    if not await appointments.set_schedule(user, partner_id, rows):
        raise _not_found()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/clinic/slots",
    response_model=OpenSlots,
    operation_id="getClinicOpenSlots",
    summary="Which parts of the next 14 days a clinic can still take (yes or no only, never counts)",
    responses=_AUTH | _NOT_FOUND,
)
async def open_slots(
    user: CurrentUserDep, appointments: AppointmentServiceDep, code: Annotated[Code, Query()]
) -> OpenSlots:
    rows = await appointments.open_slots(user, code)
    if not rows:
        raise _not_found()
    days: dict[date, dict[str, bool]] = {}
    for day, slot, is_open in rows:
        days.setdefault(day, {})[slot] = is_open
    return OpenSlots.model_validate(
        {
            "days": [
                {
                    "date": d.isoformat(),
                    "morning": parts.get("morning", False),
                    "afternoon": parts.get("afternoon", False),
                    "evening": parts.get("evening", False),
                }
                for d, parts in sorted(days.items())
            ]
        }
    )


# ── applying to register a clinic ───────────────────────────────────────────────────────────────
def _application(a: Application) -> dict[str, Any]:
    return {"id": str(a.id), "label": a.label, "status": a.status, "created_at": a.created_at.isoformat()}


@router.post(
    "/clinic/apply",
    status_code=status.HTTP_201_CREATED,
    response_model=ApplicationCreated,
    operation_id="applyToRegisterClinic",
    summary="Ask to register a clinic, hospital, lab or doctor (checked by a person before it is listed)",
    responses=_AUTH | {409: {"description": "An application from this account is already waiting."}},
)
async def apply(
    body: ApplyToJoin, user: CurrentUserDep, appointments: AppointmentServiceDep
) -> ApplicationCreated:
    created = await appointments.apply(
        user,
        label=body.label,
        kind=body.kind,
        city=body.city,
        phone=body.phone,
        registration_no=body.registration_no,
    )
    return ApplicationCreated(id=str(created))


@router.get(
    "/clinic/application",
    response_model=ApplicationState,
    response_model_exclude_none=True,
    operation_id="getMyClinicApplication",
    summary="This account's latest application to register a clinic, if it made one",
    responses=_AUTH,
)
async def my_application(user: CurrentUserDep, appointments: AppointmentServiceDep) -> ApplicationState:
    found = await appointments.application(user)
    if found is None:
        return ApplicationState()
    return ApplicationState.model_validate({"application": _application(found)})
