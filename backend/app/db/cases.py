"""Case persistence. Every function runs on a USER-scoped connection (`Database.user_session`), so RLS
applies; the explicit `owner_user_id` filters are defence in depth, so each query is correct on its own.
Nothing here writes identity: a case is a pseudonymous code, an age, a sex and free text the person typed.
"""

import secrets
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection

# No 0/O/1/I: codes are read aloud and typed by people.
_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
_CODE_ATTEMPTS = 8

# The exposed `status` comes from the latest `case_analysis` run, because the orchestration path (app_system)
# is deliberately not allowed to update public.cases: queued/running -> processing, complete/partial/failed
# as they are, and no such run -> the stored case status. A second_opinion run never changes it. `run_id`
# stays the latest run of any kind. Runs are read on the same user-scoped connection, so RLS still applies.
_SELECT = """
select c.id, c.code, c.title, c.created_at, c.concern, c.proposed_treatment, c.report_language,
       c.person_id, pe.display_name as person_name, pe.relation as person_relation, p.pregnancy_status,
       coalesce(
         case a.status when 'queued' then 'processing' when 'running' then 'processing' else a.status end,
         c.status) as status,
       c.updated_at,
       p.age_years, p.age_months, p.age_group, p.sex,
       (select count(*) from public.documents d
         where d.case_id = c.id and d.status <> 'pending_upload' and d.role = 'record') as document_count,
       (select r.id from public.workflow_runs r where r.case_id = c.id
         order by r.created_at desc limit 1) as run_id
  from public.cases c join public.patients p on p.id = c.patient_id and p.owner_user_id = c.owner_user_id
  left join public.people pe on pe.id = c.person_id and pe.owner_user_id = c.owner_user_id
  left join lateral (select r.status from public.workflow_runs r
                      where r.case_id = c.id and r.owner_user_id = c.owner_user_id
                        and r.definition = 'case_analysis'
                      order by r.created_at desc limit 1) a on true
 where c.owner_user_id = :owner and c.deletion_requested_at is null
"""


@dataclass(frozen=True, slots=True)
class CaseRow:
    id: uuid.UUID
    code: str
    title: str | None
    concern: str
    proposed_treatment: str | None
    status: str
    updated_at: datetime
    age_years: int
    sex: str
    document_count: int
    run_id: uuid.UUID | None
    created_at: datetime | None = None
    report_language: str = "en"
    age_months: int | None = None
    age_group: str | None = None
    person_id: uuid.UUID | None = None
    person_name: str | None = None
    person_relation: str | None = None
    pregnancy_status: str | None = None


def _row(m: Any) -> CaseRow:
    return CaseRow(
        id=m["id"],
        code=m["code"],
        title=m["title"],
        concern=m["concern"],
        proposed_treatment=m["proposed_treatment"],
        status=m["status"],
        updated_at=m["updated_at"],
        age_years=m["age_years"],
        sex=m["sex"],
        document_count=int(m["document_count"]),
        run_id=m["run_id"],
        created_at=m["created_at"],
        report_language=m["report_language"],
        age_months=m["age_months"],
        age_group=m["age_group"],
        person_id=m["person_id"],
        person_name=m["person_name"],
        person_relation=m["person_relation"],
        pregnancy_status=m["pregnancy_status"],
    )


class DuplicateRequestError(Exception):
    """Another request with the same Idempotency-Key created the case first (the caller re-reads it)."""


async def case_id_by_request_key(
    connection: AsyncConnection, owner: uuid.UUID, request_key: str
) -> uuid.UUID | None:
    row = (
        await connection.execute(
            text(
                "select c.id from public.cases c where c.owner_user_id = :o and c.request_key = :k"
                " and c.deletion_requested_at is null"
            ),
            {"o": owner, "k": request_key},
        )
    ).first()
    return None if row is None else row[0]


def derive_age_group(age_years: int) -> str:
    """The age band stored with a case when the person did not pick one."""
    if age_years < 1:
        return "infant"
    if age_years < 12:
        return "child"
    if age_years < 18:
        return "adolescent"
    return "older_adult" if age_years >= 65 else "adult"


def new_case_code() -> str:
    return "AC-" + "".join(secrets.choice(_CODE_ALPHABET) for _ in range(4))


async def list_cases(
    connection: AsyncConnection, owner: uuid.UUID, person_id: uuid.UUID | None = None
) -> list[CaseRow]:
    result = await connection.execute(
        text(
            _SELECT
            + " and (cast(:person as uuid) is null or c.person_id = :person) order by c.updated_at desc"
        ),
        {"owner": owner, "person": person_id},
    )
    return [_row(m) for m in result.mappings()]


async def get_case(connection: AsyncConnection, owner: uuid.UUID, case_id: uuid.UUID) -> CaseRow | None:
    result = await connection.execute(text(_SELECT + " and c.id = :id"), {"owner": owner, "id": case_id})
    m = result.mappings().first()
    return _row(m) if m else None


async def create_case(
    connection: AsyncConnection,
    owner: uuid.UUID,
    *,
    age_years: int,
    sex: str,
    concern: str,
    proposed_treatment: str | None,
    intent: str | None,
    title: str | None = None,
    report_language: str = "en",
    age_months: int | None = None,
    age_group: str | None = None,
    person_id: uuid.UUID | None = None,
    pregnancy_status: str | None = None,
    request_key: str | None = None,
) -> uuid.UUID:
    """One pseudonymous patient row and one case row. The patient row IS the case's frozen demographic
    snapshot (a trigger refuses later changes), so editing the saved profile never alters a case.
    The `awaiting_upload` status is the first state of
    a new case: the next step is adding documents."""
    patient_id, case_id = uuid.uuid4(), uuid.uuid4()
    await connection.execute(
        text(
            "insert into public.patients (id, owner_user_id, age_years, age_months, age_group, sex,"
            " pregnancy_status)"
            " values (:id, :owner, :age, :months, :grp, :sex, :preg)"
        ),
        {
            "id": patient_id,
            "owner": owner,
            "age": age_years,
            "months": age_months,
            "grp": age_group or derive_age_group(age_years),
            "sex": sex,
            "preg": pregnancy_status,
        },
    )
    for _ in range(_CODE_ATTEMPTS):
        # A savepoint, so a code collision (unique per owner) does not abort the whole transaction.
        try:
            async with connection.begin_nested():
                await connection.execute(
                    text(
                        "insert into public.cases (id, owner_user_id, patient_id, code, title, intent,"
                        " concern, proposed_treatment, status, report_language, person_id, request_key)"
                        " values (:id, :owner, :patient, :code, :title, :intent, :concern, :treatment,"
                        " 'awaiting_upload', :lang, coalesce(cast(:person as uuid),"
                        " (select pe.id from public.people pe where pe.owner_user_id = :owner"
                        " and pe.relation = 'self' and pe.deleted_at is null)), cast(:rkey as text))"
                    ),
                    {
                        "id": case_id,
                        "owner": owner,
                        "patient": patient_id,
                        "code": new_case_code(),
                        "title": title if title is not None else intent,
                        "intent": intent,
                        "concern": concern,
                        "treatment": proposed_treatment or None,
                        "lang": report_language,
                        "person": person_id,
                        "rkey": request_key,
                    },
                )
            return case_id
        except IntegrityError as exc:
            if "cases_owner_request_key_idx" in str(exc.orig):
                raise DuplicateRequestError from None
            if "cases_owner_code_key" not in str(exc.orig):
                raise
    raise RuntimeError("could not allocate a unique case code")


async def mark_deletion_requested(connection: AsyncConnection, owner: uuid.UUID, case_id: uuid.UUID) -> bool:
    """Hide the case and refuse new uploads while its files are being removed. False if it is not the
    caller's case. Works on a case that is already marked, so a failed delete can simply be retried."""
    result = await connection.execute(
        text(
            "update public.cases set deletion_requested_at = coalesce(deletion_requested_at, now())"
            " where id = :id and owner_user_id = :owner returning id"
        ),
        {"id": case_id, "owner": owner},
    )
    return result.first() is not None


async def delete_case(connection: AsyncConnection, owner: uuid.UUID, case_id: uuid.UUID) -> None:
    """Cascades to documents, records and runs; the patient row goes with it (trigger)."""
    await connection.execute(
        text("delete from public.cases where id = :id and owner_user_id = :owner"),
        {"id": case_id, "owner": owner},
    )


async def touch_case(connection: AsyncConnection, owner: uuid.UUID, case_id: uuid.UUID) -> None:
    await connection.execute(
        text("update public.cases set updated_at = now() where id = :id and owner_user_id = :owner"),
        {"id": case_id, "owner": owner},
    )


async def other_titles(
    connection: AsyncConnection, owner: uuid.UUID, exclude: uuid.UUID | None = None
) -> list[str]:
    """The titles of the caller's other cases (a case being deleted is not counted)."""
    result = await connection.execute(
        text(
            "select title from public.cases where owner_user_id = :owner and title is not null"
            " and deletion_requested_at is null and (cast(:exclude as uuid) is null or id <> :exclude)"
        ),
        {"owner": owner, "exclude": exclude},
    )
    return [r[0] for r in result]


async def update_title(
    connection: AsyncConnection, owner: uuid.UUID, case_id: uuid.UUID, title: str, source: str = "user"
) -> bool:
    """Rename a case. Only the visible name changes: the id, code, documents and runs are untouched.
    `source` is "auto" for a name we made, "user" for one the person chose (never overwritten).
    False if it is not the caller's case."""
    result = await connection.execute(
        text(
            "update public.cases set title = :title, title_source = :source, updated_at = now()"
            " where id = :id and owner_user_id = :owner and deletion_requested_at is null"
        ),
        {"title": title, "source": source, "id": case_id, "owner": owner},
    )
    return bool(result.rowcount)


async def update_report_language(
    connection: AsyncConnection, owner: uuid.UUID, case_id: uuid.UUID, language: str
) -> bool:
    """Change the language of the report. False if it is not the caller's case."""
    result = await connection.execute(
        text(
            "update public.cases set report_language = :lang, updated_at = now()"
            " where id = :id and owner_user_id = :owner and deletion_requested_at is null"
        ),
        {"lang": language, "id": case_id, "owner": owner},
    )
    return bool(result.rowcount)
