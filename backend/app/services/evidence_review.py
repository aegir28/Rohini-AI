"""Owner-scoped reads and review actions for the evidence from a person's own prescription.

Everything runs in the caller's user session, so row-level security is the access control (another
person's case is CASE_NOT_FOUND, the same as one that does not exist). Review actions are APPENDED to
an immutable trail; the current value is the newest event and the original extraction is never
touched. Logs carry codes and ids only."""

import json
import logging
import uuid
from typing import Any

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.db import cases as case_repo
from app.db.database import Database
from app.docintel import evidence_review as er
from app.docintel.evidence_stage import ARTIFACT_KIND, EvidenceBundle
from app.docintel.mark_guard import assert_inert, notes_for
from app.schemas.errors import ErrorCode
from app.schemas.evidence_review import (
    Box,
    Clarity,
    DocumentEvidence,
    EvidencePageOut,
    EvidenceReviewData,
    LineItem,
    MarkItem,
    ReviewRequest,
    ReviewResult,
    ReviewState,
)
from app.services.cases import case_not_found

logger = logging.getLogger("advisorai.evidence")


def _clarity(conf: float | None) -> Clarity:
    if conf is None:
        return "not_fully_clear"
    return "clear" if conf >= 0.8 else ("not_fully_clear" if conf >= 0.5 else "could_not_be_read")


def _bad(message: str) -> AppError:
    return AppError(ErrorCode.EVIDENCE_REVIEW_INVALID, message, status_code=422)


def _state(event: er.Event | None) -> ReviewState:
    if event is None:
        return ReviewState(status="unreviewed", version=0)
    body: dict[str, Any] = {"status": er.status_of(event), "version": event.version}
    if event.corrected:
        body["corrected"] = event.corrected
    return ReviewState.model_validate(body)


def _events(rows: Any) -> list[er.Event]:
    return [
        er.Event(
            document_id=str(r["document_id"]),
            item_kind=r["item_kind"],
            item_id=r["item_id"],
            version=int(r["version"]),
            action=r["action"],
            corrected=dict(r["corrected"] or {}),
            run_id=None if r["run_id"] is None else str(r["run_id"]),
        )
        for r in rows
    ]


def view(bundle: EvidenceBundle, events: dict[tuple[str, str, str], er.Event]) -> DocumentEvidence:
    """One document's evidence with the current review of every item."""
    doc = bundle.document_id
    pages: list[EvidencePageOut] = []
    if bundle.evidence is not None:
        for p in bundle.evidence.pages:
            rows = {a.medication_row_id: a.id for a in p.annotations if a.medication_row_id}
            del rows
            by_line: dict[str, list[str]] = {}
            for a in p.annotations:
                if a.medication_row_id:
                    by_line.setdefault(a.medication_row_id, []).append(a.id)
            row_to_span = {_row_for(s): s.id for s in p.printed_ocr}
            lines = [
                LineItem(
                    id=s.id,
                    text=s.text,
                    box=Box(x=s.geometry.x, y=s.geometry.y, width=s.geometry.width, height=s.geometry.height),
                    clarity=_clarity(s.confidence),
                    review=_state(events.get((doc, "line", s.id))),
                    mark_ids=by_line.get(_row_for(s), []),
                )
                for s in p.printed_ocr
            ]
            marks: list[MarkItem] = []
            for a in p.annotations:
                body: dict[str, Any] = {
                    "id": a.id,
                    "mark_type": a.annotation_type,
                    "box": Box(
                        x=a.geometry.x, y=a.geometry.y, width=a.geometry.width, height=a.geometry.height
                    ),
                    "clarity": _clarity(a.confidence),
                    "detector": a.detector,
                    "detector_version": a.detector_version,
                    "association": a.association_state,
                    "review": _state(events.get((doc, "mark", a.id))),
                }
                if a.medication_row_id and a.medication_row_id in row_to_span:
                    body["line_id"] = row_to_span[a.medication_row_id]
                marks.append(MarkItem.model_validate(body))
            pages.append(
                EvidencePageOut(
                    page=p.page,
                    width=p.dimensions.width,
                    height=p.dimensions.height,
                    lines=lines,
                    marks=marks,
                )
            )
    notes = notes_for(bundle)
    assert_inert(notes)
    out: dict[str, Any] = {
        "document_id": doc,
        "state": bundle.state,
        "detector_available": bool(bundle.evidence and bundle.evidence.detector_available),
        "pages": pages,
        "notes": notes,
    }
    if bundle.reason_code:
        out["reason_code"] = bundle.reason_code
    return DocumentEvidence.model_validate(out)


def _row_for(span: Any) -> str:
    from app.docintel.mark_detector import _row_id

    return str(_row_id(span))


class EvidenceReviewService:
    def __init__(self, database: Database) -> None:
        self._db = database

    async def _bundles(
        self, conn: Any, user: CurrentUser, case_id: uuid.UUID, run_id: uuid.UUID | None
    ) -> tuple[uuid.UUID | None, dict[str, EvidenceBundle]]:
        if run_id is None:
            row = (
                await conn.execute(
                    text(
                        "select run_id from public.analysis_artifacts where case_id = :c and "
                        "owner_user_id = :o"
                        " and kind = :k order by created_at desc limit 1"
                    ),
                    {"c": case_id, "o": user.user_id, "k": ARTIFACT_KIND},
                )
            ).first()
            if row is None:
                return None, {}
            run_id = row[0]
        else:
            owned = (
                await conn.execute(
                    text(
                        "select 1 from public.workflow_runs where id = :r and case_id = :c and "
                        "owner_user_id = :o"
                    ),
                    {"r": run_id, "c": case_id, "o": user.user_id},
                )
            ).first()
            if owned is None:
                raise AppError(ErrorCode.RUN_NOT_FOUND, "No such analysis.", status_code=404)
        rows = (
            await conn.execute(
                text(
                    "select key, payload from public.analysis_artifacts where run_id = :r and "
                    "owner_user_id = :o"
                    " and kind = :k"
                ),
                {"r": run_id, "o": user.user_id, "k": ARTIFACT_KIND},
            )
        ).all()
        out: dict[str, EvidenceBundle] = {}
        for key, payload in rows:
            try:
                out[str(key)] = EvidenceBundle.model_validate(payload)
            except ValidationError:
                logger.warning("evidence artifact unreadable doc=%s", key)
        return run_id, out

    async def _events_for(self, conn: Any, user: CurrentUser, case_id: uuid.UUID) -> list[er.Event]:
        rows = (
            (
                await conn.execute(
                    text(
                        "select document_id, item_kind, item_id, version, action, corrected, run_id"
                        " from public.evidence_reviews where case_id = :c and owner_user_id = :o"
                        " order by created_at"
                    ),
                    {"c": case_id, "o": user.user_id},
                )
            )
            .mappings()
            .all()
        )
        return _events(rows)

    async def get(
        self, user: CurrentUser, case_id: uuid.UUID, run_id: uuid.UUID | None
    ) -> EvidenceReviewData:
        async with self._db.user_session(user) as conn:
            if await case_repo.get_case(conn, user.user_id, case_id) is None:
                raise case_not_found()
            found_run, bundles = await self._bundles(conn, user, case_id, run_id)
            events = er.latest(await self._events_for(conn, user, case_id))
        if not bundles:
            return EvidenceReviewData(case_id=str(case_id), state="not_present")
        docs = [view(b, events) for b in bundles.values()]
        states = [d.state for d in docs]
        overall = next(
            (s for s in ("ok", "low_confidence", "detector_unavailable", "unreadable") if s in states), "ok"
        )
        body: dict[str, Any] = {"case_id": str(case_id), "state": overall, "documents": docs}
        if found_run is not None:
            body["run_id"] = str(found_run)
        return EvidenceReviewData.model_validate(body)

    async def review(
        self,
        user: CurrentUser,
        case_id: uuid.UUID,
        document_id: uuid.UUID,
        item_id: str,
        body: ReviewRequest,
        request_key: str | None,
    ) -> ReviewResult:
        corrected = self._validated_correction(body)
        async with self._db.user_session(user) as conn:
            if await case_repo.get_case(conn, user.user_id, case_id) is None:
                raise case_not_found()
            doc = (
                await conn.execute(
                    text(
                        "select 1 from public.documents where id = :d and case_id = :c and owner_user_id = :o"
                    ),
                    {"d": document_id, "c": case_id, "o": user.user_id},
                )
            ).first()
            if doc is None:
                raise AppError(ErrorCode.DOCUMENT_NOT_FOUND, "Document could not be found.", status_code=404)
            run_id, bundles = await self._bundles(conn, user, case_id, None)
            bundle = bundles.get(str(document_id))
            if bundle is None or item_id not in er.item_ids(bundle)[body.item_kind]:
                raise AppError(ErrorCode.EVIDENCE_NOT_FOUND, "That item could not be found.", status_code=404)
            if request_key is not None:
                prior = (
                    (
                        await conn.execute(
                            text(
                                "select version, action, corrected, item_id, item_kind from "
                                "public.evidence_reviews"
                                " where owner_user_id = :o and request_key = :k"
                            ),
                            {"o": user.user_id, "k": request_key},
                        )
                    )
                    .mappings()
                    .first()
                )
                if prior is not None:
                    return self._result(
                        item_id, body.item_kind, prior["version"], prior["action"], prior["corrected"]
                    )
            current = [
                e
                for e in await self._events_for(conn, user, case_id)
                if (e.document_id, e.item_kind, e.item_id) == (str(document_id), body.item_kind, item_id)
            ]
            newest = max(current, key=lambda e: e.version, default=None)
            version = 0 if newest is None else newest.version
            if newest is not None and newest.action == body.action and newest.corrected == corrected:
                return self._result(
                    item_id, body.item_kind, version, body.action, corrected
                )  # same again: no new row
            if version != body.expected_version:
                raise AppError(
                    ErrorCode.EVIDENCE_REVIEW_CONFLICT,
                    "This item changed. Please refresh and try again.",
                    status_code=409,
                    details={"current_version": version},
                )
            try:
                async with conn.begin_nested():
                    await conn.execute(
                        text(
                            "insert into public.evidence_reviews (owner_user_id, case_id, "
                            "document_id, run_id, item_kind,"
                            " item_id, version, action, corrected, note, contract_version, request_key)"
                            " values (:o, :c, :d, :r, :kind, :i, :v, :a, cast(:cor as jsonb), :n, :cv, :k)"
                        ),
                        {
                            "o": user.user_id,
                            "c": case_id,
                            "d": document_id,
                            "r": run_id,
                            "kind": body.item_kind,
                            "i": item_id,
                            "v": version + 1,
                            "a": body.action,
                            "cor": json.dumps(corrected),
                            "n": body.note,
                            "cv": body.contract_version,
                            "k": request_key,
                        },
                    )
            except IntegrityError:
                raise AppError(
                    ErrorCode.EVIDENCE_REVIEW_CONFLICT,
                    "This item changed. Please refresh and try again.",
                    status_code=409,
                    details={"current_version": version + 1},
                ) from None
        logger.info("evidence_review kind=%s action=%s version=%d", body.item_kind, body.action, version + 1)
        return self._result(item_id, body.item_kind, version + 1, body.action, corrected)

    @staticmethod
    def _result(item_id: str, kind: str, version: int, action: str, corrected: Any) -> ReviewResult:
        state: dict[str, Any] = {
            "status": {"confirm": "confirmed", "correct": "corrected", "reject": "rejected"}[action],
            "version": int(version),
        }
        if corrected:
            state["corrected"] = dict(corrected)
        return ReviewResult.model_validate({"item_id": item_id, "item_kind": kind, "review": state})

    @staticmethod
    def _validated_correction(body: ReviewRequest) -> dict[str, Any]:
        """Typed fields only. A mark can only be re-typed; a line takes the contract's medicine fields."""
        if body.action != "correct":
            if body.corrected:
                raise _bad("Only a correction carries values.")
            return {}
        if not body.corrected:
            raise _bad("A correction needs the corrected values.")
        try:
            model = er.MarkCorrection if body.item_kind == "mark" else er.LineCorrection
            return model.model_validate(body.corrected).model_dump(exclude_none=True)
        except ValidationError:
            raise _bad("Those values are not valid.") from None
