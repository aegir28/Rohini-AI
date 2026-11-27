"""Deleting an account: the files, the anonymised money record, the sign-in account (which removes every
row of the person by cascade), and one audit entry that holds no personal content.

Order matters and every step can be repeated: files first (a retry finds fewer), then the anonymised copy
of paid orders (a unique key makes a repeat change nothing), then the auth user (a missing user is fine),
then the audit row. If a step fails the person gets a calm 503 and can press the button again."""

import hashlib
import json
import logging
import uuid
from typing import Any

from sqlalchemy import text

from app.audit.writer import AuditAction, AuditRecorder
from app.auth.admin import AuthAdmin, AuthAdminError
from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.db.database import Database, SystemOperation
from app.schemas.errors import ErrorCode
from app.services.data_rights import build_receipt
from app.storage.gateway import StorageError, StorageGateway, StoragePath

logger = logging.getLogger("advisorai.account")

_RETRY = "We could not finish deleting your account. Nothing else was changed. Please try again."


def anonymous_target(user_id: uuid.UUID) -> str:
    """A one-way label for the audit row: it cannot be turned back into the user id."""
    return hashlib.sha256(f"account-erasure:{user_id}".encode()).hexdigest()[:32]


class AccountService:
    def __init__(
        self,
        database: Database,
        audit: AuditRecorder,
        storage: StorageGateway | None,
        auth_admin: AuthAdmin | None,
    ) -> None:
        self._database = database
        self._audit = audit
        self._storage = storage
        self._auth_admin = auth_admin

    async def delete(self, user: CurrentUser, *, client_ip: str | None) -> dict[str, Any]:
        """Returns the deletion receipt: counts of what was removed and what is kept and why (no content)."""
        if self._auth_admin is None or self._storage is None:
            raise AppError(ErrorCode.SERVICE_UNAVAILABLE, _RETRY, status_code=503)

        async with self._database.user_session(user) as connection:
            rows = (
                await connection.execute(
                    text("select case_id, id from public.documents where owner_user_id = :owner"),
                    {"owner": user.user_id},
                )
            ).all()
            counts = await self._counts(connection)
        paths = [StoragePath(user.user_id, case_id, document_id) for case_id, document_id in rows]
        try:
            await self._storage.delete_objects(paths)
        except StorageError:
            logger.error("account deletion: the files could not be removed")
            raise AppError(ErrorCode.STORAGE_UNAVAILABLE, _RETRY, status_code=503) from None

        async with self._database.system_session(SystemOperation.ACCOUNT_ERASE) as connection:
            await connection.execute(
                text("select public.account_erase_prepare(:owner)"), {"owner": user.user_id}
            )

        try:
            await self._auth_admin.delete_user(user.user_id)
        except AuthAdminError:
            logger.error("account deletion: the sign-in account could not be removed")
            raise AppError(ErrorCode.SERVICE_UNAVAILABLE, _RETRY, status_code=503) from None

        # No actor and a one-way target: the entry says that an account was deleted, not whose.
        await self._audit.record_completed(
            AuditAction.DATA_DELETION,
            actor=None,
            target_type="account",
            target_id=anonymous_target(user.user_id),
            client_ip=client_ip,
            metadata={"scope": "account", "count": len(paths)},
        )
        return build_receipt(counts, len(paths))

    @staticmethod
    async def _counts(connection: Any) -> dict[str, Any] | None:
        """How much of each kind there is, for the receipt. A failure here never blocks the deletion."""
        try:
            raw = (await connection.execute(text("select public.my_data_counts()"))).scalar_one()
            value = json.loads(raw) if isinstance(raw, str) else raw
            return dict(value) if isinstance(value, dict) else None
        # broad on purpose: the receipt is a courtesy; the person's deletion must still go ahead
        except Exception:
            logger.warning("account deletion: the receipt counts are unavailable")
            return None
