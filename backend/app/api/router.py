"""The /api/v1 router. New resource routers (cases, documents, analysis, ...) are included here."""

from fastapi import APIRouter

from app.core.config import API_PREFIX

from . import (
    admin,
    aliases,
    analysis,
    appointments,
    billing,
    case_share,
    cases,
    chat,
    clinic,
    consent,
    credits,
    data_rights,
    doctors,
    documents,
    evidence,
    health,
    me,
    orchestration,
    partners,
    patient_report,
    people,
    progress,
    push,
    results,
    second_opinion,
    shared,
)

api_v1 = APIRouter(prefix=API_PREFIX)
api_v1.include_router(health.router)
api_v1.include_router(admin.router)
api_v1.include_router(me.router)
api_v1.include_router(consent.router)
api_v1.include_router(data_rights.router)
api_v1.include_router(people.router)
api_v1.include_router(push.router)
api_v1.include_router(analysis.router)
api_v1.include_router(cases.router)
api_v1.include_router(progress.router)
api_v1.include_router(patient_report.router)
api_v1.include_router(chat.router)
api_v1.include_router(credits.router)
api_v1.include_router(documents.router)
api_v1.include_router(evidence.router)
api_v1.include_router(orchestration.router)
api_v1.include_router(results.router)
api_v1.include_router(second_opinion.router)
api_v1.include_router(case_share.router)
api_v1.include_router(shared.router)
api_v1.include_router(partners.router)
api_v1.include_router(clinic.router)
api_v1.include_router(billing.router)
api_v1.include_router(appointments.router)
api_v1.include_router(doctors.router)
api_v1.include_router(doctors.cities_router)
api_v1.include_router(aliases.cases_router)
api_v1.include_router(aliases.runs_router)
