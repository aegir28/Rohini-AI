"""Visit Flow v2: clock slots, bookings, the in-app notice inbox, clinic roles and invites, booking health.

Everything a patient or a clinic member does runs as themselves on the normal RLS path (migrations
20261127000001 to 20261127000003): the database functions check ownership and role and answer False or
nothing, never an error that says a record exists, to anyone else. Every state change writes its notices and
one content-free audit row inside the database, in the same transaction. After a change this service only
asks the push service to send the notices that are waiting; a push is a courtesy (flags off by default) and
never fails the request. No name, no health detail and no free text from a patient or a clinic is ever
logged or put into a notice or a push."""

import json
import logging
import uuid
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.db.database import Database, SystemOperation
from app.orchestration.reader import ResultReader
from app.orchestration.results import KINDS_FOR
from app.push.service import PushService
from app.schemas.errors import ErrorCode
from app.services.case_share import not_ready
from app.services.doctor_brief import build_doctor_brief

logger = logging.getLogger("advisorai.visit")


def parse_instant(value: str) -> datetime:
    """An ISO 8601 date-time with an offset, as an aware datetime (a slot is a real instant)."""
    try:
        moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        raise AppError(ErrorCode.VALIDATION_ERROR, "That is not a valid time.", status_code=422) from None
    if moment.tzinfo is None:
        raise AppError(
            ErrorCode.VALIDATION_ERROR, "A time needs its offset, for example +05:30.", status_code=422
        )
    return moment.astimezone(UTC)


def _reason(status: int, code: ErrorCode, message: str, reason: str) -> AppError:
    return AppError(code, message, status_code=status, details={"reason": reason})


# The database's own refusals, as plain answers with a machine-readable `details.reason` (no new ErrorCode
# values).
_REFUSALS: tuple[tuple[str, AppError], ...] = (
    (
        "consent_required",
        _reason(422, ErrorCode.VALIDATION_ERROR, "Consent is needed to send a request.", "consent_required"),
    ),
    (
        "details_invalid",
        _reason(422, ErrorCode.VALIDATION_ERROR, "Check the name, age, sex and phone.", "details_invalid"),
    ),
    (
        "share_invalid",
        _reason(422, ErrorCode.VALIDATION_ERROR, "Check what you chose to share.", "share_invalid"),
    ),
    (
        "slot_unavailable",
        _reason(409, ErrorCode.CONFLICT, "That time is not available. Pick another.", "slot_unavailable"),
    ),
    (
        "too_many_pending",
        _reason(
            409,
            ErrorCode.CONFLICT,
            "You already have three requests waiting for an answer.",
            "too_many_pending",
        ),
    ),
    (
        "too_many_requests",
        _reason(
            409,
            ErrorCode.CONFLICT,
            "Too many requests today. Please try again tomorrow.",
            "too_many_requests",
        ),
    ),
    (
        "already_requested_here",
        _reason(
            409,
            ErrorCode.CONFLICT,
            "You already have a request or visit with this clinic.",
            "already_requested_here",
        ),
    ),
    (
        "profile_invalid",
        _reason(
            422,
            ErrorCode.VALIDATION_ERROR,
            "Check the phone number and the length of the text.",
            "profile_invalid",
        ),
    ),
    (
        "action_invalid",
        _reason(422, ErrorCode.VALIDATION_ERROR, "That action is not valid.", "action_invalid"),
    ),
    (
        "attendance_invalid",
        _reason(422, ErrorCode.VALIDATION_ERROR, "Choose came or did not come.", "attendance_invalid"),
    ),
    (
        "booking_settings_invalid",
        _reason(
            422,
            ErrorCode.VALIDATION_ERROR,
            "Those booking settings are not valid.",
            "booking_settings_invalid",
        ),
    ),
    (
        "availability_invalid",
        _reason(
            422, ErrorCode.VALIDATION_ERROR, "Those opening times are not valid.", "availability_invalid"
        ),
    ),
    (
        "clinic_owner_required",
        _reason(403, ErrorCode.FORBIDDEN, "Only a clinic owner can do that.", "owner_required"),
    ),
    (
        "clinic_last_owner",
        _reason(409, ErrorCode.CONFLICT, "A clinic must keep at least one owner.", "last_owner"),
    ),
    (
        "invite_invalid",
        _reason(422, ErrorCode.VALIDATION_ERROR, "Check the email and the role.", "invite_invalid"),
    ),
    (
        "too_many_members",
        _reason(409, ErrorCode.CONFLICT, "This clinic has reached its team limit.", "too_many_members"),
    ),
)


def _db_error(exc: DBAPIError) -> AppError | None:
    message = str(getattr(exc, "orig", exc))
    if "run_not_shareable" in message:
        return not_ready()
    for needle, error in _REFUSALS:
        if needle in message:
            # A fresh copy: AppError instances are raised once.
            return AppError(
                error.code, error.message, status_code=error.status_code, details=dict(error.details)
            )
    return None


def _not_found() -> AppError:
    return AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)


class VisitService:
    def __init__(
        self, database: Database, push: PushService | None = None, *, details_retention_days: int = 0
    ) -> None:
        self._db = database
        self._push = push
        self._retention_days = details_retention_days

    # ── plumbing ────────────────────────────────────────────────────────────────────────────────
    async def _user_scalar(self, user: CurrentUser, sql: str, params: dict[str, Any]) -> Any:
        try:
            async with self._db.user_session(user) as conn:
                return (await conn.execute(text(sql), params)).scalar_one()
        except DBAPIError as exc:
            mapped = _db_error(exc)
            if mapped is not None:
                raise mapped from None
            raise

    async def _user_rows(
        self, user: CurrentUser, sql: str, params: dict[str, Any] | None = None
    ) -> list[dict[str, Any]]:
        try:
            async with self._db.user_session(user) as conn:
                rows = (await conn.execute(text(sql), params or {})).mappings().all()
        except DBAPIError as exc:
            mapped = _db_error(exc)
            if mapped is not None:
                raise mapped from None
            raise
        return [dict(r) for r in rows]

    async def _flush_push(self) -> None:
        """Send a push for notices written by the change just made. Never raises."""
        if self._push is None:
            return
        try:
            await self._push.notify_pending_notices()
        except Exception as exc:  # a courtesy: the in-app notice already exists
            logger.warning("visit_push_flush_failed error=%s", type(exc).__name__)

    # ── slots ───────────────────────────────────────────────────────────────────────────────────
    async def slots(self, user: CurrentUser, code: str, days: int) -> list[dict[str, Any]]:
        return await self._user_rows(
            user, "select slot_start, slot_end from public.clinic_slots_list(:c, :d)", {"c": code, "d": days}
        )

    async def clinic_slots(self, user: CurrentUser, partner_id: uuid.UUID, days: int) -> list[dict[str, Any]]:
        return await self._user_rows(
            user,
            "select slot_start, slot_end, held, capacity from public.clinic_slots_for_clinic(:p, :d)",
            {"p": partner_id, "d": days},
        )

    # ── the patient ─────────────────────────────────────────────────────────────────────────────
    async def request(
        self,
        user: CurrentUser,
        *,
        code: str,
        slot_start: datetime,
        consent_version: str,
        share_brief: bool,
        share_contact: bool,
        share_days: int,
        name: str,
        age: int,
        sex: str,
        booked_for: str,
        contact: str | None,
        case_id: uuid.UUID | None,
        run_id: uuid.UUID | None,
    ) -> uuid.UUID | None:
        """The new booking's id, or None when the clinic is not taking patients (never says why)."""
        new_id = await self._user_scalar(
            user,
            "select public.visit_request(:c, :s, true, :v, :sb, :sc, :sd, :n, :a, :x, :bf, :ct, :k, :r)",
            {
                "c": code,
                "s": slot_start,
                "v": consent_version,
                "sb": share_brief,
                "sc": share_contact,
                "sd": share_days,
                "n": name,
                "a": age,
                "x": sex,
                "bf": booked_for,
                "ct": contact,
                "k": case_id,
                "r": run_id,
            },
        )
        if new_id is None:
            return None
        await self._flush_push()
        return new_id if isinstance(new_id, uuid.UUID) else uuid.UUID(str(new_id))

    async def snapshot_brief(
        self, user: CurrentUser, case_id: uuid.UUID, run_id: uuid.UUID
    ) -> dict[str, Any]:
        """The doctor brief of the patient's OWN finished run, built now by the pure `build_doctor_brief` (no
        model, no network). This is what the patient is shown and what the clinic will see: it is stored with
        the request. Not finished: the same 409 as sharing an unfinished case."""
        results = await ResultReader(self._db).load(
            user, run_id, case_id, "case_analysis", KINDS_FOR["case-report"]
        )
        if results.case_report is None:
            raise not_ready()
        return build_doctor_brief(results.case_report).model_dump(mode="json")

    async def store_brief(self, user: CurrentUser, booking_id: uuid.UUID, brief: dict[str, Any]) -> bool:
        return bool(
            await self._user_scalar(
                user,
                "select public.visit_brief_snapshot_set(:i, cast(:b as jsonb))",
                {"i": booking_id, "b": json.dumps(brief)},
            )
        )

    async def clinic_brief(
        self, user: CurrentUser, partner_id: uuid.UUID, booking_id: uuid.UUID, *, record_view: bool
    ) -> dict[str, Any] | None:
        value = await self._user_scalar(
            user,
            "select public.visit_clinic_brief(:p, :i, :v)",
            {"p": partner_id, "i": booking_id, "v": record_view},
        )
        if value is None:
            return None
        return value if isinstance(value, dict) else json.loads(value)

    async def reschedule(self, user: CurrentUser, booking_id: uuid.UUID, slot_start: datetime) -> bool:
        done = bool(
            await self._user_scalar(
                user,
                "select public.visit_patient_reschedule(:i, :s)",
                {"i": booking_id, "s": slot_start},
            )
        )
        if done:
            await self._flush_push()
        return done

    # ── the clinic's profile ────────────────────────────────────────────────────────────────────
    async def profile(self, user: CurrentUser, partner_id: uuid.UUID) -> dict[str, Any] | None:
        rows = await self._user_rows(user, "select * from public.clinic_profile_get(:p)", {"p": partner_id})
        return rows[0] if rows else None

    async def set_profile(self, user: CurrentUser, partner_id: uuid.UUID, values: dict[str, Any]) -> bool:
        return bool(
            await self._user_scalar(
                user,
                "select public.clinic_profile_set(:p, :sp, :ad, :ph, cast(:lg as text[]), :ds)",
                {
                    "p": partner_id,
                    "sp": values.get("speciality"),
                    "ad": values.get("address"),
                    "ph": values.get("phone"),
                    "lg": values.get("languages") or [],
                    "ds": values.get("description"),
                },
            )
        )

    async def mine(self, user: CurrentUser) -> list[dict[str, Any]]:
        return await self._user_rows(user, "select * from public.visit_my_list()")

    async def cancel(self, user: CurrentUser, booking_id: uuid.UUID) -> bool:
        done = bool(
            await self._user_scalar(user, "select public.visit_patient_cancel(:i)", {"i": booking_id})
        )
        if done:
            await self._flush_push()
        return done

    async def respond(self, user: CurrentUser, booking_id: uuid.UUID, accept: bool) -> bool:
        done = bool(
            await self._user_scalar(
                user, "select public.visit_patient_respond(:i, :a)", {"i": booking_id, "a": accept}
            )
        )
        if done:
            await self._flush_push()
        return done

    async def shares(self, user: CurrentUser) -> list[dict[str, Any]]:
        return await self._user_rows(user, "select * from public.visit_shares_list()")

    async def revoke_share(self, user: CurrentUser, link_id: uuid.UUID) -> dict[str, Any] | None:
        """None: not this account's, or already revoked. Otherwise whether a booking was cancelled with it."""
        rows = await self._user_rows(
            user, "select revoked, booking_id, partner_id from public.visit_share_revoke(:l)", {"l": link_id}
        )
        if not rows or not rows[0]["revoked"]:
            return None
        await self._flush_push()
        return rows[0]

    # ── the clinic ──────────────────────────────────────────────────────────────────────────────
    async def roles(self, user: CurrentUser) -> list[dict[str, Any]]:
        return await self._user_rows(user, "select partner_id, role from public.clinic_my_roles()")

    async def clinic_list(
        self,
        user: CurrentUser,
        partner_id: uuid.UUID,
        *,
        status: str | None,
        since: datetime | None,
        until: datetime | None,
        limit: int,
    ) -> list[dict[str, Any]]:
        return await self._user_rows(
            user,
            "select * from public.visit_clinic_list(:p, :st, :f, :t, :n)",
            {"p": partner_id, "st": status, "f": since, "t": until, "n": limit},
        )

    async def decide(
        self, user: CurrentUser, partner_id: uuid.UUID, booking_id: uuid.UUID, action: str, note: str | None
    ) -> bool:
        done = bool(
            await self._user_scalar(
                user,
                "select public.visit_clinic_decide(:p, :i, :a, :n)",
                {"p": partner_id, "i": booking_id, "a": action, "n": note},
            )
        )
        if done:
            await self._flush_push()
        return done

    async def propose(
        self,
        user: CurrentUser,
        partner_id: uuid.UUID,
        booking_id: uuid.UUID,
        slot_start: datetime,
        note: str | None,
    ) -> bool:
        done = bool(
            await self._user_scalar(
                user,
                "select public.visit_clinic_propose(:p, :i, :s, :n)",
                {"p": partner_id, "i": booking_id, "s": slot_start, "n": note},
            )
        )
        if done:
            await self._flush_push()
        return done

    async def clinic_cancel(
        self, user: CurrentUser, partner_id: uuid.UUID, booking_id: uuid.UUID, note: str | None
    ) -> bool:
        done = bool(
            await self._user_scalar(
                user,
                "select public.visit_clinic_cancel(:p, :i, :n)",
                {"p": partner_id, "i": booking_id, "n": note},
            )
        )
        if done:
            await self._flush_push()
        return done

    async def attendance(
        self, user: CurrentUser, partner_id: uuid.UUID, booking_id: uuid.UUID, attendance: str
    ) -> bool:
        return bool(
            await self._user_scalar(
                user,
                "select public.visit_clinic_attendance(:p, :i, :a)",
                {"p": partner_id, "i": booking_id, "a": attendance},
            )
        )

    async def block(
        self, user: CurrentUser, partner_id: uuid.UUID, booking_id: uuid.UUID, blocked: bool
    ) -> bool:
        return bool(
            await self._user_scalar(
                user,
                "select public.clinic_patient_block(:p, :i, :b)",
                {"p": partner_id, "i": booking_id, "b": blocked},
            )
        )

    async def blocks(self, user: CurrentUser, partner_id: uuid.UUID) -> list[dict[str, Any]]:
        return await self._user_rows(user, "select * from public.clinic_blocks_list(:p)", {"p": partner_id})

    # ── a clinic's booking set-up ───────────────────────────────────────────────────────────────
    async def settings(self, user: CurrentUser, partner_id: uuid.UUID) -> dict[str, Any] | None:
        rows = await self._user_rows(
            user, "select * from public.clinic_booking_settings_get(:p)", {"p": partner_id}
        )
        return rows[0] if rows else None

    async def set_settings(self, user: CurrentUser, partner_id: uuid.UUID, values: dict[str, int]) -> bool:
        return bool(
            await self._user_scalar(
                user,
                "select public.clinic_booking_settings_set(:p, :sm, :c, :h, :mn, :e)",
                {
                    "p": partner_id,
                    "sm": values["slot_minutes"],
                    "c": values["capacity"],
                    "h": values["horizon_days"],
                    "mn": values["min_notice_minutes"],
                    "e": values["expiry_hours"],
                },
            )
        )

    async def availability(self, user: CurrentUser, partner_id: uuid.UUID) -> list[dict[str, Any]]:
        return await self._user_rows(
            user,
            "select weekday, start_time, end_time from public.clinic_availability_get(:p)",
            {"p": partner_id},
        )

    async def set_availability(
        self, user: CurrentUser, partner_id: uuid.UUID, windows: list[dict[str, Any]]
    ) -> bool:
        return bool(
            await self._user_scalar(
                user,
                "select public.clinic_availability_set(:p, cast(:r as jsonb))",
                {"p": partner_id, "r": json.dumps(windows)},
            )
        )

    async def closures(self, user: CurrentUser, partner_id: uuid.UUID) -> list[dict[str, Any]]:
        return await self._user_rows(
            user, "select day from public.clinic_closures_get(:p)", {"p": partner_id}
        )

    async def set_closure(
        self, user: CurrentUser, partner_id: uuid.UUID, day: Any, closed: bool
    ) -> int | None:
        result = await self._user_scalar(
            user, "select public.clinic_closure_set(:p, :d, :c)", {"p": partner_id, "d": day, "c": closed}
        )
        return None if result is None else int(result)

    # ── members, roles, invites ─────────────────────────────────────────────────────────────────
    async def members(self, user: CurrentUser, partner_id: uuid.UUID) -> list[dict[str, Any]]:
        return await self._user_rows(user, "select * from public.clinic_members_list(:p)", {"p": partner_id})

    async def set_role(
        self, user: CurrentUser, partner_id: uuid.UUID, member_id: uuid.UUID, role: str
    ) -> bool:
        return bool(
            await self._user_scalar(
                user,
                "select public.clinic_member_set_role(:p, :u, :r)",
                {"p": partner_id, "u": member_id, "r": role},
            )
        )

    async def remove_member(self, user: CurrentUser, partner_id: uuid.UUID, member_id: uuid.UUID) -> bool:
        return bool(
            await self._user_scalar(
                user, "select public.clinic_member_remove(:p, :u)", {"p": partner_id, "u": member_id}
            )
        )

    async def invite(
        self, user: CurrentUser, partner_id: uuid.UUID, email: str, role: str
    ) -> uuid.UUID | None:
        created = await self._user_scalar(
            user, "select public.clinic_member_invite(:p, :e, :r)", {"p": partner_id, "e": email, "r": role}
        )
        if created is None:
            return None
        return created if isinstance(created, uuid.UUID) else uuid.UUID(str(created))

    async def invites(self, user: CurrentUser, partner_id: uuid.UUID) -> list[dict[str, Any]]:
        return await self._user_rows(user, "select * from public.clinic_invites_list(:p)", {"p": partner_id})

    async def revoke_invite(self, user: CurrentUser, partner_id: uuid.UUID, invite_id: uuid.UUID) -> bool:
        return bool(
            await self._user_scalar(
                user, "select public.clinic_invite_revoke(:p, :i)", {"p": partner_id, "i": invite_id}
            )
        )

    async def my_invites(self, user: CurrentUser) -> list[dict[str, Any]]:
        return await self._user_rows(user, "select * from public.clinic_my_invites()")

    async def respond_invite(self, user: CurrentUser, invite_id: uuid.UUID, accept: bool) -> bool:
        return bool(
            await self._user_scalar(
                user, "select public.clinic_invite_respond(:i, :a)", {"i": invite_id, "a": accept}
            )
        )

    # ── notices ─────────────────────────────────────────────────────────────────────────────────
    async def notices(
        self,
        user: CurrentUser,
        *,
        audience: str | None,
        unread_only: bool,
        limit: int,
        before: datetime | None,
    ) -> list[dict[str, Any]]:
        return await self._user_rows(
            user,
            "select * from public.notices_list(:a, :u, :n, :b)",
            {"a": audience, "u": unread_only, "n": limit, "b": before},
        )

    async def unread(self, user: CurrentUser, audience: str | None) -> int:
        return int(await self._user_scalar(user, "select public.notices_unread_count(:a)", {"a": audience}))

    async def mark_read(self, user: CurrentUser, ids: list[uuid.UUID]) -> int:
        return int(
            await self._user_scalar(user, "select public.notices_mark_read(cast(:i as uuid[]))", {"i": ids})
        )

    async def mark_all_read(self, user: CurrentUser, audience: str | None) -> int:
        return int(await self._user_scalar(user, "select public.notices_mark_all_read(:a)", {"a": audience}))

    # ── the owner (called only after the API has checked the owner role) ────────────────────────
    async def admin_booking_health(self, days: int) -> list[dict[str, Any]]:
        async with self._db.system_session(SystemOperation.VISIT) as conn:
            rows = (
                (await conn.execute(text("select * from public.admin_booking_health(:d)"), {"d": days}))
                .mappings()
                .all()
            )
        return [dict(r) for r in rows]

    # ── the sweep ───────────────────────────────────────────────────────────────────────────────
    async def sweep_once(self) -> int:
        """Expire unanswered bookings (both sides get a notice), then push what is waiting."""
        async with self._db.system_session(SystemOperation.VISIT) as conn:
            expired = (await conn.execute(text("select id from public.visit_expire_sweep()"))).all()
        await self._flush_push()
        return len(expired)

    async def housekeeping(self) -> None:
        """Daily clean-up: old notices, and patient details past their retention (see settings)."""
        async with self._db.system_session(SystemOperation.VISIT) as conn:
            await conn.execute(text("select public.notices_purge(90)"))
            await conn.execute(text("select public.visit_details_purge(7, :d)"), {"d": self._retention_days})
