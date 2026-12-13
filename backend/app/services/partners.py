"""Partner/referral codes: the business layer for hospital and clinic tie-ups. Checking and redeeming a
code run on the system path (migration 20261117000001), since the gate they pass through is "does this
account exist", not RLS on a row the account owns. See docs/adr/0005-database-user-context.md and
SystemOperation.PARTNERS. Administering partners (create/list/set-active) also runs on the system path; the
API layer alone decides who may call those three, same as the existing `/admin/credits/*` routes.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.errors import AppError
from app.db.database import Database, SystemOperation
from app.schemas.errors import ErrorCode


def _is(exc: DBAPIError, marker: str) -> bool:
    return marker in str(getattr(exc, "orig", exc))


def invalid_code() -> AppError:
    return AppError(ErrorCode.PARTNER_CODE_INVALID, "That code is not valid.", status_code=404)


def already_used() -> AppError:
    return AppError(
        ErrorCode.PARTNER_CODE_ALREADY_USED,
        "A partner code has already been used on this account.",
        status_code=409,
    )


@dataclass(frozen=True, slots=True)
class Offer:
    label: str
    bonus_credits: int


@dataclass(frozen=True, slots=True)
class Redeemed:
    label: str
    bonus_credits: int
    balance: int


@dataclass(frozen=True, slots=True)
class PartnerRow:
    id: uuid.UUID
    code: str
    label: str
    bonus_credits: int
    active: bool
    created_at: datetime
    redemptions: int
    subscription_tier: str | None
    subscription_status: str
    monthly_price_inr: int | None
    trial_ends_at: datetime | None
    featured: bool
    hidden: bool = False
    phone_verified: bool = False
    recent_reports: int = 0


@dataclass(frozen=True, slots=True)
class NearbyRow:
    id: uuid.UUID
    code: str
    label: str
    kind: str
    city: str | None
    specialty: str | None
    phone: str | None
    booking_url: str | None
    featured: bool
    distance_km: float


@dataclass(frozen=True, slots=True)
class LeadCountsRow:
    partner_id: uuid.UUID
    code: str
    label: str
    featured: bool
    subscription_tier: str | None
    subscription_status: str
    monthly_price_inr: int | None
    viewed: int
    called: int
    directions: int
    booked: int


class PartnerService:
    def __init__(self, database: Database) -> None:
        self._db = database

    async def check(self, owner: uuid.UUID, code: str) -> Offer | None:
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            result = await conn.execute(
                text("select * from public.partner_code_check(:o, :c)"), {"o": owner, "c": code}
            )
            row = result.mappings().first()
        return None if row is None else Offer(row["label"], int(row["bonus_credits"]))

    async def redeem(self, owner: uuid.UUID, code: str) -> Redeemed:
        try:
            async with self._db.system_session(SystemOperation.PARTNERS) as conn:
                result = await conn.execute(
                    text("select * from public.partner_redeem(:o, :c)"), {"o": owner, "c": code}
                )
                row = result.mappings().one()
                balance = int(
                    (await conn.execute(text("select public.credits_balance(:o)"), {"o": owner})).scalar_one()
                )
        except DBAPIError as exc:
            if _is(exc, "partner_already_used"):
                raise already_used() from None
            if _is(exc, "partner_code_invalid"):
                raise invalid_code() from None
            raise
        return Redeemed(row["label"], int(row["bonus_credits"]), balance)

    # ── discovery: a plain nearest-match query, no model call, no AI-usage cost ──────────────────
    async def nearby(self, lat: float, lng: float, radius_km: float, limit: int) -> list[NearbyRow]:
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            rows = (
                (
                    await conn.execute(
                        text("select * from public.partners_nearby(:lat, :lng, :r, :n)"),
                        {"lat": lat, "lng": lng, "r": radius_km, "n": limit},
                    )
                )
                .mappings()
                .all()
            )
        return [NearbyRow(**dict(r)) for r in rows]

    async def cities(self) -> list[tuple[str, int]]:
        """Cities with at least one listed partner, most partners first: the "choose your city" list."""
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            rows = (
                (await conn.execute(text("select city, partners from public.partner_cities()")))
                .mappings()
                .all()
            )
        return [(str(r["city"]), int(r["partners"])) for r in rows]

    async def in_city(self, city: str, limit: int) -> list[NearbyRow]:
        """The listed partners of one city, for a person who searches without sharing a location."""
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            rows = (
                (
                    await conn.execute(
                        text("select * from public.partners_in_city(:c, :n)"), {"c": city, "n": limit}
                    )
                )
                .mappings()
                .all()
            )
        return [NearbyRow(**dict(r)) for r in rows]

    async def record_lead(self, owner: uuid.UUID, partner_id: uuid.UUID, action: str) -> bool:
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            return bool(
                (
                    await conn.execute(
                        text("select public.partner_lead_record(:o, :p, :a)"),
                        {"o": owner, "p": partner_id, "a": action},
                    )
                ).scalar_one()
            )

    async def record_report(self, owner: uuid.UUID, partner_id: uuid.UUID, reason: str) -> bool:
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            return bool(
                (
                    await conn.execute(
                        text("select public.partner_report_record(:o, :p, :r)"),
                        {"o": owner, "p": partner_id, "r": reason},
                    )
                ).scalar_one()
            )

    async def admin_clear_reports(self, partner_id: uuid.UUID) -> None:
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            ok = (
                await conn.execute(text("select public.admin_partner_clear_reports(:p)"), {"p": partner_id})
            ).scalar()
        if not ok:
            raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)

    async def admin_set_phone_verified(self, partner_id: uuid.UUID, verified: bool) -> None:
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            ok = (
                await conn.execute(
                    text("select public.admin_partner_set_phone_verified(:p, :v)"),
                    {"p": partner_id, "v": verified},
                )
            ).scalar()
        if not ok:
            raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)

    # ── administration (gated by the API layer, not by this grant) ───────────────────────────────
    async def admin_create(
        self,
        code: str,
        label: str,
        bonus_credits: int,
        created_by: uuid.UUID,
        kind: str = "hospital",
        city: str | None = None,
        lat: float | None = None,
        lng: float | None = None,
        specialty: str | None = None,
        phone: str | None = None,
        booking_url: str | None = None,
        subscription_tier: str = "solo_doctor",
        trial_days: int = 30,
    ) -> PartnerRow:
        try:
            async with self._db.system_session(SystemOperation.PARTNERS) as conn:
                row = (
                    (
                        await conn.execute(
                            text(
                                "select * from public.admin_partner_create"
                                "(:c, :l, :b, :u, :k, :city, :lat, :lng, :sp, :ph, :bu, :tier, :td)"
                            ),
                            {
                                "c": code,
                                "l": label,
                                "b": bonus_credits,
                                "u": created_by,
                                "k": kind,
                                "city": city,
                                "lat": lat,
                                "lng": lng,
                                "sp": specialty,
                                "ph": phone,
                                "bu": booking_url,
                                "tier": subscription_tier,
                                "td": trial_days,
                            },
                        )
                    )
                    .mappings()
                    .one()
                )
        except DBAPIError as exc:
            if _is(exc, "partners_code_key") or _is(exc, "duplicate key"):
                raise AppError(ErrorCode.CONFLICT, "That code is already taken.", status_code=409) from None
            raise
        return PartnerRow(**dict(row))

    async def admin_set_subscription(
        self, partner_id: uuid.UUID, tier: str, monthly_price_inr: int, status: str
    ) -> bool:
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            row = (
                await conn.execute(
                    text("select public.admin_partner_set_subscription(:i, :t, :p, :s)"),
                    {"i": partner_id, "t": tier, "p": monthly_price_inr, "s": status},
                )
            ).scalar()
        if not row:
            raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)
        return bool(row)

    async def admin_add_member(self, partner_id: uuid.UUID, email: str) -> None:
        """Give an existing account access to a partner's workspace. 404 if no such account or partner."""
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            ok = (
                await conn.execute(
                    text("select public.admin_partner_member_add(:p, :e)"), {"p": partner_id, "e": email}
                )
            ).scalar()
        if not ok:
            raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)

    async def admin_set_active(self, partner_id: uuid.UUID, active: bool) -> bool:
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            row = (
                await conn.execute(
                    text("select public.admin_partner_set_active(:i, :a)"), {"i": partner_id, "a": active}
                )
            ).scalar()
        if row is None:
            raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)
        return bool(row)

    async def admin_set_limits(
        self, partner_id: uuid.UUID, max_redemptions: int | None, expires_at: datetime | None
    ) -> None:
        """Cap how many accounts may redeem a code and/or when it stops working (None clears)."""
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            ok = (
                await conn.execute(
                    text("select public.admin_partner_set_limits(:i, :m, :e)"),
                    {"i": partner_id, "m": max_redemptions, "e": expires_at},
                )
            ).scalar()
        if not ok:
            raise AppError(ErrorCode.NOT_FOUND, "Not found.", status_code=404)

    async def admin_list(self) -> list[PartnerRow]:
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            rows = (await conn.execute(text("select * from public.admin_partner_list()"))).mappings().all()
        return [PartnerRow(**dict(r)) for r in rows]

    async def admin_leads_summary(self) -> list[LeadCountsRow]:
        async with self._db.system_session(SystemOperation.PARTNERS) as conn:
            result = await conn.execute(text("select * from public.admin_partner_leads_summary()"))
            rows = result.mappings().all()
        return [LeadCountsRow(**dict(r)) for r in rows]
