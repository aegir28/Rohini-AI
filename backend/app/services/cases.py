"""Case lifecycle: create, read, delete. Ownership is enforced twice, in the SQL filters and by RLS.

Deleting a case follows the blueprint's purge order (workflow WF05): mark the case so it disappears and
takes no new uploads, remove its files from storage, then delete the rows, then audit. If the storage
step fails the rows are kept (still marked), the caller is told to retry, and a retry finishes the job.
"""

import logging
import uuid
from datetime import UTC, datetime

from app.audit.writer import AuditAction, AuditWriter
from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.db import cases as case_repo
from app.db import documents as document_repo
from app.db.database import Database
from app.schemas.case_api import CaseSummary, NewCaseInput, RenameCaseInput
from app.schemas.errors import ErrorCode
from app.services import people as people_repo
from app.services.case_title import clean_title, distinct_title, suggest_title
from app.storage.gateway import StorageError, StorageGateway, StoragePath

logger = logging.getLogger("advisorai.cases")


def case_not_found() -> AppError:
    # Another person's case and a case that does not exist look identical.
    return AppError(ErrorCode.CASE_NOT_FOUND, "Case could not be found.", status_code=404)


def to_summary(row: case_repo.CaseRow) -> CaseSummary:
    body: dict[str, object] = {
        "id": str(row.id),
        "code": row.code,
        "age_years": row.age_years,
        "sex": row.sex,
        "concern": row.concern,
        "status": row.status,
        "document_count": row.document_count,
        "updated_at": row.updated_at.isoformat(),
    }
    optional = {
        "proposed_treatment": row.proposed_treatment,
        "run_id": str(row.run_id) if row.run_id else None,
        "title": row.title,
        "report_language": row.report_language,
        "age_months": row.age_months,
        "age_group": row.age_group,
        "pregnancy_status": row.pregnancy_status,
        "person_id": str(row.person_id) if row.person_id else None,
        "person_name": row.person_name,
        "person_relation": row.person_relation,
    }
    body.update({k: v for k, v in optional.items() if v is not None})
    return CaseSummary.model_validate(body)


class CaseService:
    def __init__(self, database: Database, audit: AuditWriter, storage: StorageGateway | None) -> None:
        self._database = database
        self._audit = audit
        self._storage = storage

    async def list(self, user: CurrentUser, person_id: uuid.UUID | None = None) -> list[CaseSummary]:
        async with self._database.user_session(user) as connection:
            rows = (
                await case_repo.list_cases(connection, user.user_id, person_id)
                if person_id is not None
                else await case_repo.list_cases(connection, user.user_id)
            )
            return [to_summary(r) for r in rows]

    async def get(self, user: CurrentUser, case_id: uuid.UUID) -> CaseSummary:
        async with self._database.user_session(user) as connection:
            row = await case_repo.get_case(connection, user.user_id, case_id)
        if row is None:
            raise case_not_found()
        return to_summary(row)

    async def create(
        self,
        user: CurrentUser,
        data: NewCaseInput,
        *,
        client_ip: str | None,
        request_key: str | None = None,
    ) -> CaseSummary:
        return (await self.create_idempotent(user, data, client_ip=client_ip, request_key=request_key))[0]

    async def create_idempotent(
        self,
        user: CurrentUser,
        data: NewCaseInput,
        *,
        client_ip: str | None,
        request_key: str | None = None,
    ) -> tuple[CaseSummary, bool]:
        """(case, created). The same `request_key` from the same account returns the SAME case with
        created=False and makes nothing new; two requests racing on one key still make one case (the
        unique index decides)."""
        if request_key is not None:
            replay = await self._replay(user, request_key)
            if replay is not None:
                return replay, False
        try:
            return await self._create(user, data, client_ip=client_ip, request_key=request_key), True
        except case_repo.DuplicateRequestError:
            assert request_key is not None
            replay = await self._replay(user, request_key)
            if replay is None:  # the first request's case was deleted in between: the key stays spent
                raise AppError(
                    ErrorCode.CONFLICT, "This request was already used.", status_code=409
                ) from None
            return replay, False

    async def _replay(self, user: CurrentUser, request_key: str) -> CaseSummary | None:
        async with self._database.user_session(user) as connection:
            case_id = await case_repo.case_id_by_request_key(connection, user.user_id, request_key)
            if case_id is None:
                return None
            row = await case_repo.get_case(connection, user.user_id, case_id)
        return None if row is None else to_summary(row)

    async def _create(
        self,
        user: CurrentUser,
        data: NewCaseInput,
        *,
        client_ip: str | None,
        request_key: str | None,
    ) -> CaseSummary:
        async with self._database.user_session(user) as connection:
            taken = await case_repo.other_titles(connection, user.user_id)
            # The case's frozen demographic snapshot comes from the SELECTED person, never from the account
            # owner (or from whatever the client sent). Without a person the client's values are used, as
            # before, and the case is linked to the owner's own entry.
            age_years: int = data.age_years
            age_months: int | None = data.age_months
            age_group: str | None = data.age_group
            sex: str = data.sex
            pregnancy: str | None = None
            person_id: uuid.UUID | None = None
            if data.person_id is not None:
                person = await people_repo.get_person(connection, user.user_id, uuid.UUID(data.person_id))
                if person is None:
                    raise people_repo.person_not_found()
                snap = people_repo.snapshot_of(person)
                age_years, age_months, age_group = snap.age_years, snap.age_months, snap.age_group
                sex, pregnancy = snap.sex, snap.pregnancy_status
                person_id = person["id"]
            # No person given: the repository links the case to the owner's own entry in the same statement.
            extra = {"request_key": request_key} if request_key is not None else {}
            case_id = await case_repo.create_case(
                connection,
                user.user_id,
                age_years=age_years,
                sex=sex,
                concern=data.concern,
                proposed_treatment=data.proposed_treatment,
                intent=data.intent,
                title=None,
                report_language=data.report_language,
                age_months=age_months,
                age_group=age_group,
                person_id=person_id,
                pregnancy_status=pregnancy,
                **extra,
            )
            row = await case_repo.get_case(connection, user.user_id, case_id)
            assert row is not None  # we just created it, as this user, inside RLS
            # Suggested from the person's own words, then made distinct from their other cases (the
            # code is only known once the row exists, so it is applied here).
            title = distinct_title(
                suggest_title(data.concern, data.intent),
                taken,
                created=(row.created_at or datetime.now(UTC)).date(),
                code=row.code,
            )
            await case_repo.update_title(connection, user.user_id, case_id, title, source="auto")
            row = await case_repo.get_case(connection, user.user_id, case_id)
        assert row is not None
        await self._audit.record_completed(
            AuditAction.CASE_CREATE,
            actor=user.user_id,
            target_type="case",
            target_id=str(case_id),
            client_ip=client_ip,
        )
        return to_summary(row)

    async def rename(
        self, user: CurrentUser, case_id: uuid.UUID, data: RenameCaseInput, *, client_ip: str | None
    ) -> CaseSummary:
        """Change only the visible name. The case id, code, links, documents and runs are untouched, and every
        view reads the name from the case, so the new name shows everywhere."""
        wanted = clean_title(data.title)
        if not wanted:
            raise AppError(ErrorCode.VALIDATION_ERROR, "A case name cannot be empty.", status_code=422)
        async with self._database.user_session(user) as connection:
            current = await case_repo.get_case(connection, user.user_id, case_id)
            if current is None:
                raise case_not_found()
            taken = await case_repo.other_titles(connection, user.user_id, exclude=case_id)
            title = distinct_title(
                wanted,
                taken,
                created=(current.created_at or datetime.now(UTC)).date(),
                code=current.code,
            )
            if not await case_repo.update_title(connection, user.user_id, case_id, title):
                raise case_not_found()
            row = await case_repo.get_case(connection, user.user_id, case_id)
        assert row is not None
        await self._audit.record_completed(
            AuditAction.CASE_UPDATE,
            actor=user.user_id,
            target_type="case",
            target_id=str(case_id),
            client_ip=client_ip,
        )
        return to_summary(row)

    async def set_report_language(
        self, user: CurrentUser, case_id: uuid.UUID, language: str, *, client_ip: str | None
    ) -> CaseSummary:
        """Change the language the report is written in. It applies to the next analysis."""
        async with self._database.user_session(user) as connection:
            if not await case_repo.update_report_language(connection, user.user_id, case_id, language):
                raise case_not_found()
            row = await case_repo.get_case(connection, user.user_id, case_id)
        assert row is not None
        await self._audit.record_completed(
            AuditAction.CASE_UPDATE,
            actor=user.user_id,
            target_type="case",
            target_id=str(case_id),
            client_ip=client_ip,
        )
        return to_summary(row)

    async def delete(self, user: CurrentUser, case_id: uuid.UUID, *, client_ip: str | None) -> None:
        async with self._database.user_session(user) as connection:
            if not await case_repo.mark_deletion_requested(connection, user.user_id, case_id):
                raise case_not_found()
            document_ids = await document_repo.all_document_ids(connection, user.user_id, case_id)

        if document_ids:
            if self._storage is None:
                raise AppError(
                    ErrorCode.STORAGE_UNAVAILABLE,
                    "We could not remove the files right now. Please try again.",
                    status_code=503,
                )
            try:
                await self._storage.delete_objects(
                    [StoragePath(user.user_id, case_id, d) for d in document_ids]
                )
            except StorageError:
                logger.error("storage delete failed for a case; rows kept so the delete can be retried")
                raise AppError(
                    ErrorCode.STORAGE_UNAVAILABLE,
                    "We could not remove the files right now. Please try again.",
                    status_code=503,
                ) from None

        async with self._database.user_session(user) as connection:
            await case_repo.delete_case(connection, user.user_id, case_id)

        for action in (AuditAction.CASE_DELETE, AuditAction.DATA_DELETION):
            await self._audit.record_completed(
                action,
                actor=user.user_id,
                target_type="case",
                target_id=str(case_id),
                client_ip=client_ip,
                metadata={"scope": "case", "count": len(document_ids)},
            )
