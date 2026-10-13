"""The download log and the administrator's artifact reader, against the real database: a person logs a download of their
own case, cannot log one for somebody else's, the log carries ids and a version only, and the administrator can read the
stored results of a run through the fixed reader."""

import uuid
from collections.abc import Callable, Coroutine
from typing import Any

import pytest

from app.auth.dependencies import CurrentUser
from app.db.database import Database
from app.metrics.admin import list_report_downloads, read_run_artifacts, record_report_download
from app.orchestration.store import PostgresOrchestrationStore
from app.orchestration.workflows import WorkflowRegistry
from tests.integration.conftest import Admin, insert_case

pytestmark = pytest.mark.anyio
MakeUser = Callable[[], Coroutine[Any, Any, CurrentUser]]


async def test_downloads_are_logged_and_only_for_your_own_case(
    database: Database, make_user: MakeUser, admin: Admin
) -> None:
    owner, other = await make_user(), await make_user()
    ids = await insert_case(database, owner)
    case_id = ids["case"]
    new_id = await record_report_download(
        database, owner.user_id, case_id, run_id=None, version=2, kind="user"
    )
    assert isinstance(new_id, uuid.UUID)
    with pytest.raises(LookupError):
        await record_report_download(database, other.user_id, case_id, run_id=None, version=1, kind="user")
    # the administrator's full analysis is logged for any case
    await record_report_download(database, other.user_id, case_id, run_id=None, version=2, kind="full")
    log = await list_report_downloads(database, 10)
    assert {(r["kind"], r["version"]) for r in log} >= {("user", 2), ("full", 2)}
    assert all(set(r) == {"id", "created_at", "user_id", "case_id", "run_id", "version", "kind"} for r in log)
    rows = await admin("select count(*) as n from public.report_downloads where case_id = :c", {"c": case_id})
    assert rows[0]["n"] == 2


async def test_the_administrator_reads_the_stored_results_of_a_run(
    database: Database, make_user: MakeUser
) -> None:
    store = PostgresOrchestrationStore(database)
    user = await make_user()
    ids = await insert_case(database, user, with_document=True)
    wf = WorkflowRegistry.from_file().get("case_analysis")
    run, _ = await store.create_run(
        user.user_id, ids["case"], "full-analysis-0001", wf.id, wf.stage_ids, wf.version
    )
    await store.put_artifact(run, "case_report", "-", "case_report.v3", "ok", {"guard": {"status": "passed"}})
    await store.put_artifact(run, "quality_log", "-", "quality_log.v1", "ok", {"fixes": []})
    await store.put_artifact(run, "own_description", "x", "own.v1", "ok", {"secret": "not in the list"})
    got = await read_run_artifacts(database, run)
    assert {a["kind"] for a in got} == {"case_report", "quality_log"}, "only the fixed list of kinds"
