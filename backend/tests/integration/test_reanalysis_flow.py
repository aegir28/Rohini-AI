"""Re-analysis against the real database: the mode is chosen from what changed (new files mean a full re-read), a quick
run starts with the cached reading of the earlier one, the note is kept on the run, versions are listed in order, and the
administrator can start one for any case."""

import uuid
from collections.abc import Callable, Coroutine
from typing import Any

import pytest
from sqlalchemy import text

from app.auth.dependencies import CurrentUser
from app.db.database import Database
from app.orchestration.contracts import OrchestrationStart
from app.orchestration.starter import AnalysisStarter
from app.orchestration.store import PostgresOrchestrationStore
from app.orchestration.workflows import WorkflowRegistry
from tests.integration.conftest import Admin, insert_case

pytestmark = pytest.mark.anyio
MakeUser = Callable[[], Coroutine[Any, Any, CurrentUser]]


class RecordingN8n:
    def __init__(self) -> None:
        self.started: list[OrchestrationStart] = []

    async def start(self, message: OrchestrationStart) -> None:
        self.started.append(message)


async def test_modes_notes_versions_and_admin_batches(
    database: Database, make_user: MakeUser, admin: Admin
) -> None:
    store = PostgresOrchestrationStore(database)
    n8n = RecordingN8n()
    starter = AnalysisStarter(database, store, n8n, WorkflowRegistry.from_file())  # type: ignore[arg-type]
    user = await make_user()
    ids = await insert_case(database, user, with_document=True)
    case_id = ids["case"]
    wf = WorkflowRegistry.from_file().get("case_analysis")

    # the first review, finished, with its cached reading of the document and of the person's own words
    first, _ = await store.create_run(
        user.user_id, case_id, "first-run-0001", wf.id, wf.stage_ids, wf.version
    )
    for kind, key in (
        ("document_text", str(ids["document"])),
        ("facts", str(ids["document"])),
        ("document_text", "own_description"),
    ):
        await store.put_artifact(
            first,
            kind,
            key,
            "document_text.v1",
            "ok",
            {"x": 1},
        )
    await store.finish_run(first, "complete", None, [])

    run, created, mode = await starter.reanalyze(user, case_id, "reanalysis-0001", note="focus on my cough")
    assert (created, mode) == (True, "quick"), "nothing was added since the last review: quick"
    row = (
        await admin(
            "select reanalysis_mode, user_note, baseline_run_id from public.workflow_runs where id = :r",
            {"r": run},
        )
    )[0]
    assert (row["reanalysis_mode"], row["user_note"], row["baseline_run_id"]) == (
        "quick",
        "focus on my cough",
        first,
    )
    rows = await admin("select kind, key from public.analysis_artifacts where run_id = :r", {"r": run})
    kept = {(r["kind"], r["key"]) for r in rows}
    doc = str(ids["document"])
    assert kept == {("document_text", doc), ("facts", doc)}, (
        "the cached reading is copied, the own words are not"
    )
    assert n8n.started[-1].run_id == str(run)
    await store.finish_run(run, "complete", None, [])

    # a new file: the same request now means a full re-read
    new_doc = uuid.uuid4()
    async with database.user_session(user) as conn:
        await conn.execute(
            text(
                "insert into public.documents (id, case_id, type, title, status, storage_path)"
                " values (:d, :c, 'lab', 'new.pdf', 'ready', :p)"
            ),
            {"d": new_doc, "c": case_id, "p": f"{user.user_id}/{case_id}/{new_doc}"},
        )
    run2, _, mode2 = await starter.reanalyze(user, case_id, "reanalysis-0002")
    assert mode2 == "full"
    assert (
        await admin("select count(*)::int as n from public.analysis_artifacts where run_id = :r", {"r": run2})
    )[0]["n"] == 0
    await store.finish_run(run2, "complete", None, [])
    forced = await starter.reanalyze(user, case_id, "reanalysis-0003", mode="quick")
    assert forced[2] == "quick", "the full run already read the new file, so a quick one is fine again"
    await store.finish_run(forced[0], "complete", None, [])

    versions = await starter.versions(user, case_id)
    assert [v["version"] for v in versions] == [1, 2, 3, 4]
    assert [v["mode"] for v in versions] == ["first", "quick", "full", "quick"]
    assert versions[1]["note"] == "focus on my cough"

    # the administrator re-analyses any case
    assert await starter.admin_reanalyze(case_id, "quick", "admin-batch-0001") == "started"
    assert await starter.admin_reanalyze(case_id, "quick", "admin-batch-0002") == "running", "one at a time"
    assert await starter.admin_reanalyze(uuid.uuid4(), "quick", "admin-batch-0003") == "not_found"
