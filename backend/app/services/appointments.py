"""Appointment requests and applications to register a clinic. Everything a patient or a clinic member does
runs as
themselves on the normal RLS path (migration 20261122000001): the database functions check ownership and
membership and
return nothing, never an error, to anyone else. The only system-role calls are the lookups that say whom to
notify, and
a push notice is a courtesy that never fails the request (the answer is already saved)."""

import json
import logging
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.auth.dependencies import CurrentUser
from app.casemodel.doctor_brief import PatientBasics, build_doctor_brief
from app.core.errors import AppError
from app.db.database import Database, SystemOperation
from app.push.service import ANSWER_BODY, BRIEF_BODY, REQUEST_BODY, PushService
from app.schemas.errors import ErrorCode
from app.services.case_share import not_ready

logger = logging.getLogger("advisorai.appointments")


@dataclass(frozen=True, slots=True)
class MyAppointment:
    id: uuid.UUID
    clinic_label: str
    clinic_phone: str | None
    preferred_date: date
    slot: str
    status: str
    reply_note: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ClinicAppointment:
    id: uuid.UUID
    preferred_date: date
    slot: str
    patient_label: str | None
    is_new_patient: bool
    status: str
    reply_note: str | None
    link_id: uuid.UUID | None
    created_at: datetime
    attendance: str | None = None


@dataclass(frozen=True, slots=True)
class Application:
    id: uuid.UUID
    label: str
    status: str
    created_at: datetime


def _db_error(exc: DBAPIError) -> AppError | None:
    """The database's own refusals, as plain answers."""
    message = str(getattr(exc, "orig", exc))
    if "run_not_shareable" in message:
        return not_ready()
    if "appointment_invalid_date" in message:
        return AppError(
            ErrorCode.VALIDATION_ERROR, "Pick a day from today to 30 days ahead.", status_code=422
        )
    if "appointment_invalid_slot" in message:
        return AppError(ErrorCode.VALIDATION_ERROR, "Pick morning, afternoon or evening.", status_code=422)
    if "appointment_slot_unavailable" in message:
        return AppError(ErrorCode.CONFLICT, "That time was just taken. Pick another.", status_code=409)
    if "schedule_invalid" in message:
        return AppError(ErrorCode.VALIDATION_ERROR, "Those opening hours are not valid.", status_code=422)
    if "attendance_invalid" in message:
        return AppError(ErrorCode.VALIDATION_ERROR, "Choose came or did not come.", status_code=422)
    if "appointment_too_many" in message:
        return AppError(
            ErrorCode.CONFLICT, "You already have five requests waiting for an answer.", status_code=409
        )
    if "application_already_pending" in message:
        return AppError(
            ErrorCode.CONFLICT,
            "Your application is already with us and waiting to be checked.",
            status_code=409,
        )
    return None


class AppointmentService:
    def __init__(self, database: Database, push: PushService | None = None) -> None:
        self._db = database
        self._push = push

    # ── the patient ─────────────────────────────────────────────────────────────────────────────
    async def request(
        self,
        user: CurrentUser,
        *,
        code: str,
        day: date,
        slot: str,
        label: str | None,
        case_id: uuid.UUID | None,
        run_id: uuid.UUID | None,
    ) -> uuid.UUID | None:
        """The new request's id, or None when the clinic is not taking patients (never says why)."""
        try:
            async with self._db.user_session(user) as conn:
                result = await conn.execute(
                    text("select public.appointment_request(:c, :d, :s, :l, true, :k, :r)"),
                    {"c": code, "d": day, "s": slot, "l": label, "k": case_id, "r": run_id},
                )
                new_id = result.scalar_one()
        except DBAPIError as exc:
            mapped = _db_error(exc)
            if mapped is not None:
                raise mapped from None
            raise
        if new_id is None:
            return None
        await self._notify_clinic(new_id)
        return new_id if isinstance(new_id, uuid.UUID) else uuid.UUID(str(new_id))

    async def mine(self, user: CurrentUser) -> list[MyAppointment]:
        async with self._db.user_session(user) as conn:
            rows = (await conn.execute(text("select * from public.appointment_my()"))).mappings().all()
        return [MyAppointment(**dict(r)) for r in rows]

    async def cancel(self, user: CurrentUser, appointment_id: uuid.UUID) -> bool:
        async with self._db.user_session(user) as conn:
            result = await conn.execute(text("select public.appointment_cancel(:i)"), {"i": appointment_id})
            return bool(result.scalar_one())

    # ── the clinic ──────────────────────────────────────────────────────────────────────────────
    async def for_clinic(self, user: CurrentUser, partner_id: uuid.UUID) -> list[ClinicAppointment]:
        async with self._db.user_session(user) as conn:
            rows = (
                (await conn.execute(text("select * from public.clinic_appointments(:p)"), {"p": partner_id}))
                .mappings()
                .all()
            )
        # Read only the columns this version knows (the database may carry newer ones, such as attendance).
        known = ClinicAppointment.__dataclass_fields__.keys()
        return [ClinicAppointment(**{k: v for k, v in dict(r).items() if k in known}) for r in rows]

    async def decide(
        self,
        user: CurrentUser,
        partner_id: uuid.UUID,
        appointment_id: uuid.UUID,
        status: str,
        reply: str | None,
    ) -> bool:
        async with self._db.user_session(user) as conn:
            result = await conn.execute(
                text("select public.clinic_appointment_decide(:p, :i, :s, :r)"),
                {"p": partner_id, "i": appointment_id, "s": status, "r": reply},
            )
            done = bool(result.scalar_one())
        if done:
            await self._notify_patient(appointment_id)
            if status == "confirmed":
                await self._notify_brief(partner_id, appointment_id, decided_by=user.user_id)
        return done

    async def brief(
        self, user: CurrentUser, partner_id: uuid.UUID, appointment_id: uuid.UUID
    ) -> dict[str, Any] | None:
        """The doctor brief of a CONFIRMED appointment that carries a case. None for anything else (not a
        member, not confirmed, no case attached, the patient took the case back): the caller answers 404.

        Plain code over the stored report: no model call, so opening it costs no AI usage."""
        async with self._db.user_session(user) as conn:
            row = (
                (
                    await conn.execute(
                        text("select * from public.clinic_appointment_brief_source(:p, :i)"),
                        {"p": partner_id, "i": appointment_id},
                    )
                )
                .mappings()
                .first()
            )
        if row is None:
            return None
        payload = row["case_report"]
        report = payload if isinstance(payload, dict) else json.loads(payload)
        basics = PatientBasics(age_years=row["age_years"], sex=row["sex"], pregnant=row["pregnant"])
        visit = {"date": row["preferred_date"].isoformat(), "slot": str(row["slot"])}
        return build_doctor_brief(report, basics, visit=visit)

    async def attendance(
        self, user: CurrentUser, partner_id: uuid.UUID, appointment_id: uuid.UUID, attendance: str
    ) -> bool:
        """Mark a confirmed appointment whose day has come. False: not yours, not confirmed, or too early."""
        try:
            async with self._db.user_session(user) as conn:
                result = await conn.execute(
                    text("select public.clinic_appointment_attendance(:p, :i, :a)"),
                    {"p": partner_id, "i": appointment_id, "a": attendance},
                )
                return bool(result.scalar_one())
        except DBAPIError as exc:
            mapped = _db_error(exc)
            if mapped is not None:
                raise mapped from None
            raise

    # ── the clinic's opening hours ──────────────────────────────────────────────────────────────
    async def schedule(self, user: CurrentUser, partner_id: uuid.UUID) -> list[tuple[int, str, int]]:
        async with self._db.user_session(user) as conn:
            rows = (
                (
                    await conn.execute(
                        text("select weekday, slot, capacity from public.clinic_schedule_get(:p)"),
                        {"p": partner_id},
                    )
                )
                .mappings()
                .all()
            )
        return [(int(r["weekday"]), str(r["slot"]), int(r["capacity"])) for r in rows]

    async def set_schedule(
        self, user: CurrentUser, partner_id: uuid.UUID, rows: list[dict[str, Any]]
    ) -> bool:
        try:
            async with self._db.user_session(user) as conn:
                result = await conn.execute(
                    text("select public.clinic_schedule_set(:p, cast(:r as jsonb))"),
                    {"p": partner_id, "r": json.dumps(rows)},
                )
                return bool(result.scalar_one())
        except DBAPIError as exc:
            mapped = _db_error(exc)
            if mapped is not None:
                raise mapped from None
            raise

    async def open_slots(self, user: CurrentUser, code: str) -> list[tuple[date, str, bool]]:
        """What a patient may pick here. Empty: the clinic is not taking patients (never says why)."""
        async with self._db.user_session(user) as conn:
            rows = (
                (
                    await conn.execute(
                        text("select day, slot, is_open from public.clinic_open_slots(:c)"), {"c": code}
                    )
                )
                .mappings()
                .all()
            )
        return [(r["day"], str(r["slot"]), bool(r["is_open"])) for r in rows]

    # ── applying to register a clinic ───────────────────────────────────────────────────────────
    async def apply(
        self, user: CurrentUser, *, label: str, kind: str, city: str, phone: str, registration_no: str | None
    ) -> uuid.UUID:
        try:
            async with self._db.user_session(user) as conn:
                result = await conn.execute(
                    text("select public.clinic_apply(:l, :k, :c, :p, :r)"),
                    {"l": label, "k": kind, "c": city, "p": phone, "r": registration_no},
                )
                new_id = result.scalar_one()
        except DBAPIError as exc:
            mapped = _db_error(exc)
            if mapped is not None:
                raise mapped from None
            raise
        return new_id if isinstance(new_id, uuid.UUID) else uuid.UUID(str(new_id))

    async def application(self, user: CurrentUser) -> Application | None:
        async with self._db.user_session(user) as conn:
            row = (await conn.execute(text("select * from public.clinic_apply_status()"))).mappings().first()
        return None if row is None else Application(**dict(row))

    # ── the administrator (called only after the API has checked the owner role) ────────────────
    async def admin_applications(self) -> list[dict[str, Any]]:
        async with self._db.system_session(SystemOperation.APPOINTMENTS) as conn:
            rows = (
                (await conn.execute(text("select * from public.admin_partner_application_list()")))
                .mappings()
                .all()
            )
        return [dict(r) for r in rows]

    async def admin_decide(
        self,
        application_id: uuid.UUID,
        *,
        approve: bool,
        code: str | None,
        lat: float | None,
        lng: float | None,
        phone_verified: bool,
    ) -> uuid.UUID | None:
        """Approve (returns the new partner's id) or reject (None). Decided or unknown: 404."""
        async with self._db.system_session(SystemOperation.APPOINTMENTS) as conn:
            known = (
                await conn.execute(
                    text(
                        "select 1 from public.admin_partner_application_list() "
                        "where id = :i and status = 'pending'"
                    ),
                    {"i": application_id},
                )
            ).first()
            if known is None:
                raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)
            partner = (
                await conn.execute(
                    text("select public.admin_partner_application_decide(:i, :a, :c)"),
                    {"i": application_id, "a": approve, "c": code},
                )
            ).scalar()
            if approve and partner is not None and lat is not None and lng is not None:
                await conn.execute(
                    text("select public.admin_partner_set_location(:p, :la, :ln)"),
                    {"p": partner, "la": lat, "ln": lng},
                )
        if approve and partner is not None and phone_verified:
            await self._set_phone_verified(partner)
        if partner is None:
            return None
        return partner if isinstance(partner, uuid.UUID) else uuid.UUID(str(partner))

    async def _set_phone_verified(self, partner_id: Any) -> None:
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            await conn.execute(
                text("select public.admin_partner_set_phone_verified(:p, true)"), {"p": partner_id}
            )

    async def admin_set_location(self, partner_id: uuid.UUID, lat: float, lng: float) -> None:
        async with self._db.system_session(SystemOperation.APPOINTMENTS) as conn:
            ok = (
                await conn.execute(
                    text("select public.admin_partner_set_location(:p, :la, :ln)"),
                    {"p": partner_id, "la": lat, "ln": lng},
                )
            ).scalar()
        if not ok:
            raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)

    # ── notices (a courtesy: the request or answer is already saved) ────────────────────────────
    async def _notify_clinic(self, request_id: Any) -> None:
        if self._push is None:
            return
        try:
            async with self._db.system_session(SystemOperation.APPOINTMENTS) as conn:
                info = (
                    (
                        await conn.execute(
                            text("select * from public.appointment_notify_info(:i)"), {"i": request_id}
                        )
                    )
                    .mappings()
                    .first()
                )
                if info is None:
                    return
                members = (
                    await conn.execute(
                        text("select user_id from public.partner_member_ids(:p)"), {"p": info["partner_id"]}
                    )
                ).all()
            for (member,) in members:
                await self._push.notify_owner(member, REQUEST_BODY, {"kind": "appointment_request"})
        except Exception:  # a notice must never fail the request
            logger.warning("appointment_request_notice_failed", exc_info=True)

    async def _notify_brief(
        self, partner_id: uuid.UUID, request_id: uuid.UUID, *, decided_by: uuid.UUID
    ) -> None:
        """Tells the clinic's other members a brief is ready (the one who confirmed sees it on screen)."""
        if self._push is None:
            return
        try:
            async with self._db.system_session(SystemOperation.APPOINTMENTS) as conn:
                members = (
                    await conn.execute(
                        text("select user_id from public.partner_member_ids(:p)"), {"p": partner_id}
                    )
                ).all()
            for (member,) in members:
                if member != decided_by:
                    await self._push.notify_owner(
                        member, BRIEF_BODY, {"kind": "appointment_brief", "appointment_id": str(request_id)}
                    )
        except Exception:  # a notice must never fail the answer, which is already saved
            logger.warning("appointment_brief_notice_failed", exc_info=True)

    async def _notify_patient(self, request_id: uuid.UUID) -> None:
        if self._push is None:
            return
        try:
            async with self._db.system_session(SystemOperation.APPOINTMENTS) as conn:
                info = (
                    (
                        await conn.execute(
                            text("select * from public.appointment_notify_info(:i)"), {"i": request_id}
                        )
                    )
                    .mappings()
                    .first()
                )
            if info is not None:
                await self._push.notify_owner(
                    info["patient_user_id"], ANSWER_BODY, {"kind": "appointment_answer"}
                )
        except Exception:  # best-effort push notice: failure is logged and must not fail the answer itself
            logger.warning("appointment_answer_notice_failed", exc_info=True)
