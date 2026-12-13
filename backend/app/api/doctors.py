"""GET /cases/{case_id}/doctors-nearby: tied-up doctors and clinics near the person, best match for this
report first.

The report already says which kind of specialist to see. This ranks the partners within the radius
(10 km by default) by how well their specialty fits it, then general physicians, then the rest, nearest
first within each group. A paid (featured) listing never rises above a better clinical match. Plain SQL
and word matching: no model call, so finding a doctor costs nothing from the AI usage budget.

The location is used for this one query and is never stored. Without one, a city can be given instead
(`GET /partners/cities` lists the cities that have listed doctors); distances are then not known."""

import json
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Query
from sqlalchemy import text

from app.api.dependencies import DatabaseDep, PartnerServiceDep
from app.api.partners import _nearby_out
from app.api.profile_scope import PROFILE_SCOPED_CASE
from app.auth.dependencies import CurrentUserDep
from app.core.errors import AppError
from app.schemas.doctor_brief import DoctorsNearCase, MatchedDoctor, PartnerCities, PartnerCity
from app.schemas.errors import ErrorCode
from app.services.cases import case_not_found
from app.services.doctor_match import rank, wanted_from_report

router = APIRouter(prefix="/cases/{case_id}", tags=["appointments"])
cities_router = APIRouter(tags=["appointments"])

# Partners read before ranking, so a specialist a little further away is not cut off by nearer others.
_POOL = 50


@router.get(
    "/doctors-nearby",
    dependencies=PROFILE_SCOPED_CASE,
    response_model=DoctorsNearCase,
    response_model_exclude_none=True,
    operation_id="getDoctorsNearCase",
    summary="Doctors and clinics near you, the best match for this report first",
    responses={
        401: {"description": "Missing, invalid or expired token."},
        404: {"description": "No such case."},
    },
)
async def doctors_near_case(
    case_id: uuid.UUID,
    user: CurrentUserDep,
    database: DatabaseDep,
    partners: PartnerServiceDep,
    lat: Annotated[float | None, Query(ge=-90, le=90)] = None,
    lng: Annotated[float | None, Query(ge=-180, le=180)] = None,
    city: Annotated[str | None, Query(min_length=1, max_length=80)] = None,
    radius_km: Annotated[float, Query(ge=1, le=50)] = 10,
    limit: Annotated[int, Query(ge=1, le=30)] = 10,
) -> DoctorsNearCase:
    by_location = lat is not None and lng is not None
    if not by_location and not (city and city.strip()):
        raise AppError(ErrorCode.VALIDATION_ERROR, "Share your location or choose a city.", status_code=422)
    report: dict[str, Any] | None = None
    run_id: uuid.UUID | None = None
    async with database.user_session(user) as conn:
        known = (
            await conn.execute(
                text("select 1 as ok from public.cases where id = :c and owner_user_id = :o"),
                {"c": case_id, "o": user.user_id},
            )
        ).first()
        if known is None:
            raise case_not_found()
        row = (
            (
                await conn.execute(
                    text(
                        "select r.id as run_id, a.payload from public.workflow_runs r"
                        " join public.analysis_artifacts a on a.run_id = r.id and a.kind = 'case_report'"
                        " where r.case_id = :c and r.owner_user_id = :o"
                        " and r.status in ('complete', 'partial')"
                        " order by r.created_at desc limit 1"
                    ),
                    {"c": case_id, "o": user.user_id},
                )
            )
            .mappings()
            .first()
        )
    if row is not None:
        run_id = row["run_id"]
        payload = row["payload"]
        report = payload if isinstance(payload, dict) else json.loads(payload)
    suggested, fields = wanted_from_report(report)
    if by_location:
        assert lat is not None and lng is not None
        rows = await partners.nearby(lat, lng, radius_km, _POOL)
        where: dict[str, Any] = {"radius_km": radius_km}
    else:
        assert city is not None
        rows = await partners.in_city(city.strip(), _POOL)
        where = {"city": city.strip()}
    ranked = rank(rows, fields)[:limit]
    found = [
        MatchedDoctor(**_nearby_out(r).model_dump(exclude_none=True), match=match) for r, match in ranked
    ]
    # WireModel rejects an explicit null (ADR 0001): no finished report, no run id.
    extra: dict[str, Any] = {"run_id": run_id} if run_id is not None else {}
    return DoctorsNearCase(suggested=suggested, doctors=found, **where, **extra)


@cities_router.get(
    "/partners/cities",
    response_model=PartnerCities,
    operation_id="listPartnerCities",
    summary="Cities with listed doctors and clinics, for searching without sharing a location",
    responses={401: {"description": "Missing, invalid or expired token."}},
)
async def partner_cities(user: CurrentUserDep, partners: PartnerServiceDep) -> PartnerCities:
    del user  # signed-in only; the list is the same for everyone
    return PartnerCities(cities=[PartnerCity(city=c, partners=n) for c, n in await partners.cities()])
