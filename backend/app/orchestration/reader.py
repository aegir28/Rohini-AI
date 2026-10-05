"""Owner-scoped reads of a case's finished results (the DB half of `results.py`).

Every query runs in the caller's user session, so row-level security is the access control: a person reads their own
runs, artifacts and question states and nothing else. No system path, no service key.
"""

import uuid
from collections.abc import Collection

from sqlalchemy import text

from app.auth.dependencies import CurrentUser
from app.db.database import Database
from app.orchestration.results import RunResults, parse_results

FINISHED = ("complete", "partial")


class ResultReader:
    def __init__(self, database: Database) -> None:
        self._db = database

    async def latest_run(
        self, user: CurrentUser, case_id: uuid.UUID, definition: str
    ) -> tuple[uuid.UUID, str | None] | None:
        """The newest finished run of `definition` for this case (its id and its baseline run id, if any)."""
        async with self._db.user_session(user) as conn:
            row = (
                await conn.execute(
                    text(
                        "select id, baseline_run_id from public.workflow_runs"
                        " where case_id = :c and owner_user_id = :o and definition = :d"
                        " and status in ('complete', 'partial')"
                        " order by finished_at desc nulls last, created_at desc limit 1"
                    ),
                    {"c": case_id, "o": user.user_id, "d": definition},
                )
            ).first()
        return None if row is None else (row[0], None if row[1] is None else str(row[1]))

    async def load(
        self,
        user: CurrentUser,
        run_id: uuid.UUID,
        case_id: uuid.UUID,
        definition: str,
        kinds: Collection[str],
    ) -> RunResults:
        async with self._db.user_session(user) as conn:
            rows = (
                await conn.execute(
                    text(
                        "select kind, key, status, payload from public.analysis_artifacts"
                        " where run_id = :r and owner_user_id = :o and kind = any(:kinds)"
                    ),
                    {"r": run_id, "o": user.user_id, "kinds": list(kinds)},
                )
            ).all()
            states = (
                await conn.execute(
                    text(
                        "select question_id, status, note from public.question_states"
                        " where run_id = :r and owner_user_id = :o"
                    ),
                    {"r": run_id, "o": user.user_id},
                )
            ).all()
        results = parse_results(run_id, case_id, definition, [(r[0], r[1], r[2], dict(r[3])) for r in rows])
        results.states = {s[0]: (s[1], s[2]) for s in states}
        return results

    async def second_opinion_state(self, user: CurrentUser, case_id: uuid.UUID) -> tuple[str, str | None]:
        """(status, document title): none | processing | ready, from the person's own documents and runs."""
        async with self._db.user_session(user) as conn:
            doc = (
                await conn.execute(
                    text(
                        "select title from public.documents where case_id = :c and owner_user_id = :o"
                        " and role = 'second_opinion' and status <> 'duplicate'"
                        " order by created_at desc limit 1"
                    ),
                    {"c": case_id, "o": user.user_id},
                )
            ).first()
            run = (
                await conn.execute(
                    text(
                        "select status from public.workflow_runs where case_id = :c and owner_user_id = :o"
                        " and definition = 'second_opinion' order by created_at desc limit 1"
                    ),
                    {"c": case_id, "o": user.user_id},
                )
            ).first()
        name = None if doc is None else str(doc[0])
        if run is None or doc is None:
            return "none", name
        if run[0] in ("queued", "running"):
            return "processing", name
        return ("ready", name) if run[0] in FINISHED else ("none", name)
