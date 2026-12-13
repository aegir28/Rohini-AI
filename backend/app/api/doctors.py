"""GET /cases/{case_id}/doctors-nearby: tied-up doctors and clinics near the person, best match for this
report first.

The report already says which kind of specialist to see. This ranks the partners within the radius
(10 km by default) by how well their specialty fits it, then general physicians, then the rest, nearest
first within each group. A paid (featured) listing never rises above a better clinical match. Plain SQL
and word matching: no model call, so finding a doctor costs nothing from the AI usage budget.

The location is used for this one query and is never stored."""

import json
import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Query
from sqlalchemy import text

from app.api.dependencies import DatabaseDep, PartnerServiceDep
from app.api.partners import _nearby_out
from app.api.profile_scope import PROFILE_SCOPED_CASE
from app.auth.dependencies import CurrentUserDep
from app.schemas.doctor_brief import DoctorsNearCase, MatchedDoctor
from app.services.cases import case_not_found
from app.services.doctor_match import rank, wanted_from_report

router = APIRouter(prefix="/cases/{case_id}", tags=["appointments"])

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
    lat: Annotated[float, Query(ge=-90, le=90)],
    lng: Annotated[float, Query(ge=-180, le=180)],
    radius_km: Annotated[float, Query(ge=1, le=50)] = 10,
    limit: Annotated[int, Query(ge=1, le=30)] = 10,
) -> DoctorsNearCase:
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
    ranked = rank(await partners.nearby(lat, lng, radius_km, _POOL), fields)[:limit]
    found = [
        MatchedDoctor(**_nearby_out(r).model_dump(exclude_none=True), match=match) for r, match in ranked
    ]
    # WireModel rejects an explicit null (ADR 0001): no finished report, no run id.
    extra = {"run_id": run_id} if run_id is not None else {}
    return DoctorsNearCase(suggested=suggested, radius_km=radius_km, doctors=found, **extra)
