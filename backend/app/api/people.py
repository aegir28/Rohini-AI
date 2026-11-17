"""/people: the people one account looks after (the owner and a few family members). Owner-scoped throughout: the
owner is always the verified caller, and another account's person is "not found"."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Header, Response, status

from app.api.dependencies import DatabaseDep, PeopleServiceDep
from app.auth.dependencies import CurrentUserDep
from app.casemodel.trends import person_trends
from app.core.errors import AppError
from app.db import cases as case_repo
from app.orchestration.reader import ResultReader
from app.schemas.errors import ErrorCode
from app.schemas.people import NewPerson, PeopleList, Person, PersonPatch, PersonTrends
from app.services.people import get_person

router = APIRouter(prefix="/people", tags=["people"])

_AUTH: dict[int | str, dict[str, Any]] = {401: {"description": "Missing, invalid or expired token."}}
_NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"description": "No such person for this account."}}


@router.get(
    "",
    response_model=PeopleList,
    response_model_exclude_none=True,
    operation_id="listPeople",
    summary="The owner and the family members the caller looks after",
    responses=_AUTH,
)
async def list_people(user: CurrentUserDep, people: PeopleServiceDep) -> PeopleList:
    return await people.list(user)


@router.post(
    "",
    response_model=Person,
    response_model_exclude_none=True,
    status_code=status.HTTP_201_CREATED,
    operation_id="addPerson",
    summary="Add a family member (needs the tick that says the caller may share their health information)",
    responses=_AUTH | {409: {"description": "The account already has the most people it allows."}},
)
async def add_person(
    body: NewPerson,
    user: CurrentUserDep,
    people: PeopleServiceDep,
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", pattern=r"^[A-Za-z0-9_.:-]{8,128}$")
    ] = None,
) -> Person:
    return await people.add(user, body, idempotency_key)


@router.patch(
    "/{person_id}",
    response_model=Person,
    response_model_exclude_none=True,
    operation_id="updatePerson",
    summary="Change a person's name, sex, age or pregnancy status (relation and consent never change)",
    responses=_AUTH | _NOT_FOUND,
)
async def update_person(
    person_id: uuid.UUID, body: PersonPatch, user: CurrentUserDep, people: PeopleServiceDep
) -> Person:
    return await people.update(user, person_id, body)


@router.delete(
    "/{person_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    operation_id="removePerson",
    summary="Remove a family member (their earlier cases stay)",
    responses=_AUTH | _NOT_FOUND,
)
async def remove_person(person_id: uuid.UUID, user: CurrentUserDep, people: PeopleServiceDep) -> Response:
    await people.remove(user, person_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


MAX_TREND_CASES = 30


@router.get(
    "/{person_id}/trends",
    response_model=PersonTrends,
    response_model_exclude_none=True,
    operation_id="getPersonTrends",
    summary="The same lab values across all of one person's reports, over time",
    responses=_AUTH | _NOT_FOUND,
)
async def get_person_trends(
    person_id: uuid.UUID, user: CurrentUserDep, database: DatabaseDep
) -> PersonTrends:
    """Reads only this account's own finished reports (row-level security), runs no model and reads no document."""
    async with database.user_session(user) as conn:
        if await get_person(conn, user.user_id, person_id) is None:
            raise AppError(ErrorCode.NOT_FOUND, "No such person.", status_code=404)
        cases = await case_repo.list_cases(conn, user.user_id, person_id)
    reader = ResultReader(database)
    reports: list[tuple[str, dict[str, Any]]] = []
    for case in cases[:MAX_TREND_CASES]:  # newest first, so the newest report wins a repeated date
        found = await reader.latest_run(user, case.id, "case_analysis")
        if found is None:
            continue
        results = await reader.load(user, found[0], case.id, "case_analysis", {"case_report"})
        if results.case_report is not None:
            reports.append((str(case.id), results.case_report))
    series = person_trends(reports)
    return PersonTrends.model_validate({"series": series, "reports_used": len(reports)})
