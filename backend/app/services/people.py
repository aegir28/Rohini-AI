"""Family members: list, add, edit and soft-delete the people one account looks after, and take a case's
demographic snapshot from the SELECTED person.

Everything runs in the caller's user session, so row-level security is the access control (another account's person
is "not found", the same as one that does not exist). The system role has no access to people at all. Names never
leave the account. Logs carry codes and ids only."""

import logging
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.db.database import Database
from app.schemas.errors import ErrorCode
from app.schemas.people import (
    ADULT_AGE,
    NewPerson,
    PeopleList,
    Person,
    PersonPatch,
    parse_dob,
)

logger = logging.getLogger("advisorai.people")

MAX_PROFILES = 5  # the owner plus four; the same number is enforced by the database
MAX_OTHERS = MAX_PROFILES - 1

_COLUMNS = (
    "id, display_name, relation, sex, date_of_birth, age_years, age_months, age_updated_at, pregnancy_status,"
    " consent_basis, consent_version, consented_at, created_at, deleted_at"
)


@dataclass(frozen=True, slots=True)
class Snapshot:
    """What a new case freezes about its person."""

    age_years: int
    age_months: int | None
    age_group: str
    sex: str
    pregnancy_status: str | None


def _months_between(start: date, end: date) -> int:
    months = (end.year - start.year) * 12 + (end.month - start.month)
    return months - (1 if end.day < start.day else 0)


def age_in_months(row: dict[str, Any], today: date) -> int | None:
    """Whole months old today: from the date of birth, or from the approximate age moved on by the time since it was
    told. None when the person has no age yet (only the owner's own entry can be like that)."""
    dob = row.get("date_of_birth")
    if dob is not None:
        return max(0, _months_between(dob, today))
    years = row.get("age_years")
    if years is None:
        return None
    told: datetime | None = row.get("age_updated_at")
    elapsed = max(0, _months_between(told.date(), today)) if told is not None else 0
    return int(years) * 12 + int(row.get("age_months") or 0) + elapsed


def age_group_for(total_months: int) -> str:
    years = total_months // 12
    if total_months < 1:
        return "newborn"
    if years < 1:
        return "infant"
    if years < 12:
        return "child"
    if years < 18:
        return "adolescent"
    return "older_adult" if years >= 65 else "adult"


def snapshot_of(row: dict[str, Any], today: date | None = None) -> Snapshot:
    today = today or datetime.now(UTC).date()
    months = age_in_months(row, today)
    if months is None or row.get("sex") is None:
        raise AppError(ErrorCode.PERSON_INCOMPLETE, "Add this person's age and sex first.", status_code=422)
    years = min(months // 12, 120)
    pregnancy = row.get("pregnancy_status") if row["sex"] in ("F", "X") else None
    return Snapshot(
        age_years=years,
        age_months=(months % 12) if years < 1 else None,
        age_group=age_group_for(months),
        sex=row["sex"],
        pregnancy_status=pregnancy,
    )


def person_not_found() -> AppError:
    return AppError(ErrorCode.PERSON_NOT_FOUND, "That person could not be found.", status_code=404)


def _out(row: dict[str, Any]) -> Person:
    body: dict[str, Any] = {
        "id": str(row["id"]),
        "display_name": row["display_name"],
        "relation": row["relation"],
        "is_self": row["relation"] == "self",
        "created_at": row["created_at"].isoformat(),
    }
    for key in ("sex", "pregnancy_status", "consent_basis"):
        if row.get(key) is not None:
            body[key] = row[key]
    # The age shown is today's: a stored age moves on with time, a date of birth is worked out. (Cases freeze it.)
    months = age_in_months(row, datetime.now(UTC).date())
    if months is not None:
        body["age_years"] = min(120, months // 12)
        if months < 24:
            body["age_months"] = months % 12
    if row.get("date_of_birth") is not None:
        body["date_of_birth"] = row["date_of_birth"].isoformat()
    if row.get("consented_at") is not None:
        body["consented_at"] = row["consented_at"].isoformat()
    return Person.model_validate(body)


async def get_person(
    conn: AsyncConnection, owner: uuid.UUID, person_id: uuid.UUID, *, live_only: bool = True
) -> dict[str, Any] | None:
    row = (
        (
            await conn.execute(
                text(
                    f"select {_COLUMNS} from public.people where id = :i and owner_user_id = :o"
                    + (" and deleted_at is null" if live_only else "")
                ),
                {"i": person_id, "o": owner},
            )
        )
        .mappings()
        .first()
    )
    return dict(row) if row else None


async def ensure_self(conn: AsyncConnection, owner: uuid.UUID) -> dict[str, Any]:
    """The owner's own entry, made from the saved patient profile the first time it is needed."""
    row = (
        (
            await conn.execute(
                text(
                    f"select {_COLUMNS} from public.people where owner_user_id = :o and relation = 'self' and deleted_at is null"
                ),
                {"o": owner},
            )
        )
        .mappings()
        .first()
    )
    if row is not None:
        return dict(row)
    await conn.execute(
        text(
            "insert into public.people (owner_user_id, display_name, relation, sex, age_years, age_months, age_updated_at)"
            " select user_id, 'Me', 'self', patient_sex, patient_age_years, patient_age_months,"
            "        case when patient_age_years is null then null else coalesce(patient_profile_updated_at, now()) end"
            "   from public.profiles where user_id = :o on conflict do nothing"
        ),
        {"o": owner},
    )
    row = (
        (
            await conn.execute(
                text(
                    f"select {_COLUMNS} from public.people where owner_user_id = :o and relation = 'self' and deleted_at is null"
                ),
                {"o": owner},
            )
        )
        .mappings()
        .first()
    )
    if row is None:  # no profile row: nothing to make an entry from (cannot happen for a signed-in account)
        raise person_not_found()
    return dict(row)


async def sync_self_from_profile(conn: AsyncConnection, owner: uuid.UUID) -> None:
    """The saved patient profile is the owner's own entry: keep the two the same."""
    await ensure_self(conn, owner)
    await conn.execute(
        text(
            "update public.people pe set sex = p.patient_sex, age_years = p.patient_age_years,"
            " age_months = p.patient_age_months, date_of_birth = null,"
            " age_updated_at = case when p.patient_age_years is null then null else now() end"
            "   from public.profiles p where p.user_id = pe.owner_user_id and pe.owner_user_id = :o"
            "    and pe.relation = 'self' and pe.deleted_at is null"
        ),
        {"o": owner},
    )


class PeopleService:
    def __init__(self, database: Database, max_others: int) -> None:
        self._db = database
        # The owner plus four others is the most a database allows (trigger people_live_cap); config can only lower it.
        self._max_others = min(max_others, MAX_OTHERS)

    async def list(self, user: CurrentUser) -> PeopleList:
        async with self._db.user_session(user) as conn:
            me = await ensure_self(conn, user.user_id)
            rows = (
                (
                    await conn.execute(
                        text(
                            f"select {_COLUMNS} from public.people where owner_user_id = :o and deleted_at is null"
                            " and relation <> 'self' order by created_at, id"
                        ),
                        {"o": user.user_id},
                    )
                )
                .mappings()
                .all()
            )
        people = [_out(me), *[_out(dict(r)) for r in rows]]
        return PeopleList(
            people=people, max_others=self._max_others, slots_left=max(0, self._max_others - len(rows))
        )

    async def add(self, user: CurrentUser, body: NewPerson, request_key: str | None) -> Person:
        today = datetime.now(UTC).date()
        dob = parse_dob(body.date_of_birth) if body.date_of_birth else None
        months = _months_between(dob, today) if dob else (body.age_years or 0) * 12 + (body.age_months or 0)
        # A minor is added by a parent or guardian; an adult by someone who has their permission.
        basis = "guardian" if months < ADULT_AGE * 12 else "permission"
        async with self._db.user_session(user) as conn:
            await ensure_self(conn, user.user_id)
            if request_key is not None:
                prior = (
                    (
                        await conn.execute(
                            text(
                                f"select {_COLUMNS} from public.people where owner_user_id = :o and request_key = :k"
                            ),
                            {"o": user.user_id, "k": request_key},
                        )
                    )
                    .mappings()
                    .first()
                )
                if prior is not None:  # the same request again: the same person, nothing new
                    return _out(dict(prior))
            live = (
                await conn.execute(
                    text(
                        "select count(*) from public.people where owner_user_id = :o and deleted_at is null"
                        " and relation <> 'self'"
                    ),
                    {"o": user.user_id},
                )
            ).scalar()
            if int(live or 0) >= self._max_others:
                raise AppError(
                    ErrorCode.PERSON_LIMIT_REACHED,
                    "You have added the most people this account allows.",
                    status_code=409,
                    details={"max_others": self._max_others},
                )
            try:
                async with conn.begin_nested():
                    row = (
                        (
                            await conn.execute(
                                text(
                                    "insert into public.people (owner_user_id, display_name, relation, sex,"
                                    " date_of_birth, age_years, age_months, age_updated_at, pregnancy_status,"
                                    " consent_basis, consent_version, consented_at, request_key)"
                                    " values (:o, :n, :rel, :sex, :dob, :ay, :am, :told, :preg, :basis, :ver, now(), :k)"
                                    f" returning {_COLUMNS}"
                                ),
                                {
                                    "o": user.user_id,
                                    "n": body.display_name,
                                    "rel": body.relation,
                                    "sex": body.sex,
                                    "dob": dob,
                                    "ay": body.age_years,
                                    "am": body.age_months,
                                    "told": datetime.now(UTC) if body.age_years is not None else None,
                                    "preg": body.pregnancy_status,
                                    "basis": basis,
                                    "ver": body.consent.version,
                                    "k": request_key,
                                },
                            )
                        )
                        .mappings()
                        .one()
                    )
            except IntegrityError as exc:
                if "profile_limit" in str(
                    exc.orig
                ):  # the database's own cap (five live profiles per account)
                    raise AppError(
                        ErrorCode.PERSON_LIMIT_REACHED,
                        "You have added the most people this account allows.",
                        status_code=409,
                        details={"max_others": self._max_others},
                    ) from None
                raise AppError(
                    ErrorCode.VALIDATION_ERROR, "Please check the details.", status_code=422
                ) from None
        logger.info("person_added basis=%s", basis)
        return _out(dict(row))

    async def update(self, user: CurrentUser, person_id: uuid.UUID, body: PersonPatch) -> Person:
        async with self._db.user_session(user) as conn:
            current = await get_person(conn, user.user_id, person_id)
            if current is None:
                raise person_not_found()
            sets: dict[str, Any] = {}
            data = body.model_dump(exclude_unset=True)
            for key in ("display_name", "sex", "pregnancy_status"):
                if key in data:
                    sets[key] = data[key]
            if "date_of_birth" in data:
                sets |= {
                    "date_of_birth": parse_dob(data["date_of_birth"]),
                    "age_years": None,
                    "age_months": None,
                    "age_updated_at": None,
                }
            elif "age_years" in data:
                sets |= {
                    "date_of_birth": None,
                    "age_years": data["age_years"],
                    "age_months": data.get("age_months"),
                    "age_updated_at": datetime.now(UTC),
                }
            sex = sets.get("sex", current["sex"])
            if sets.get("pregnancy_status") is not None and sex == "M":
                raise AppError(ErrorCode.VALIDATION_ERROR, "Please check the details.", status_code=422)
            if sex == "M":
                sets["pregnancy_status"] = None
            assignments = ", ".join(f"{k} = :{k}" for k in sets)
            try:
                async with conn.begin_nested():
                    row = (
                        (
                            await conn.execute(
                                text(
                                    f"update public.people set {assignments} where id = :id and owner_user_id = :o"
                                    f" and deleted_at is null returning {_COLUMNS}"
                                ),
                                {**sets, "id": person_id, "o": user.user_id},
                            )
                        )
                        .mappings()
                        .first()
                    )
            except IntegrityError:
                raise AppError(
                    ErrorCode.VALIDATION_ERROR, "Please check the details.", status_code=422
                ) from None
            if row is None:
                raise person_not_found()
            if current["relation"] == "self":
                # The owner's own entry and the saved patient profile are one thing.
                await conn.execute(
                    text(
                        "update public.profiles set patient_sex = :sex, patient_age_years = :ay, patient_age_months = :am,"
                        " patient_profile_updated_at = now() where user_id = :o"
                    ),
                    {
                        "sex": row["sex"],
                        "ay": snapshot_age(dict(row)),
                        "am": row["age_months"],
                        "o": user.user_id,
                    },
                )
        return _out(dict(row))

    async def remove(self, user: CurrentUser, person_id: uuid.UUID) -> None:
        """Soft delete. Their earlier cases stay, labelled with the name they had. Removing twice is fine."""
        async with self._db.user_session(user) as conn:
            current = await get_person(conn, user.user_id, person_id, live_only=False)
            if current is None:
                raise person_not_found()
            if current["deleted_at"] is not None:
                return
            if current["relation"] == "self":
                raise AppError(
                    ErrorCode.VALIDATION_ERROR, "Your own entry cannot be removed.", status_code=422
                )
            await conn.execute(
                text("update public.people set deleted_at = now() where id = :i and owner_user_id = :o"),
                {"i": person_id, "o": user.user_id},
            )


def snapshot_age(row: dict[str, Any]) -> int | None:
    months = age_in_months(row, datetime.now(UTC).date())
    return None if months is None else min(months // 12, 120)
