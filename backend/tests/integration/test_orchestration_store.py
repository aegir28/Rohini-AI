"""PostgresOrchestrationStore against the real roles: steps come from the definition, idempotency, the system
path's active-run-only access, and the owner's RLS read of artifacts."""

from collections.abc import Callable, Coroutine
from typing import Any

import pytest
from sqlalchemy import text

from app.auth.dependencies import CurrentUser
from app.db.database import Database
from app.orchestration.store import PostgresOrchestrationStore
from tests.integration.conftest import Admin, insert_case

pytestmark = pytest.mark.anyio
MakeUser = Callable[[], Coroutine[Any, Any, CurrentUser]]


async def test_steps_are_created_from_the_given_stage_list_whatever_its_length(
    database: Database, make_user: MakeUser, admin: Admin
) -> None:
    store = PostgresOrchestrationStore(database)
    user = await make_user()
    case_id = (await insert_case(database, user))["case"]
    stages = [f"stage_{n:02d}" for n in range(1, 18)]  # 17: not 14
    run_id, created = await store.create_run(
        user.user_id, case_id, "key-integration-1", "case_analysis", stages, 3
    )
    again, created2 = await store.create_run(
        user.user_id, case_id, "key-integration-1", "case_analysis", stages, 3
    )
    assert (created, created2, run_id == again) == (True, False, True)
    rows = await admin(
        "select n, node, status from public.workflow_steps where run_id = :r order by n", {"r": run_id}
    )
    assert [r["node"] for r in rows] == stages and [r["n"] for r in rows] == list(range(1, 18))
    run = (
        await admin(
            "select definition, definition_version, orchestrator from public.workflow_runs where id = :r",
            {"r": run_id},
        )
    )[0]
    assert (run["definition"], run["definition_version"], run["orchestrator"]) == (
        "case_analysis",
        "3",
        "n8n",
    )
    # progress follows the actual number of steps, not a constant
    await store.set_step(run_id, "stage_01", "done")
    progress = (await admin("select progress from public.workflow_runs where id = :r", {"r": run_id}))[0][
        "progress"
    ]
    assert abs(float(progress) - 1 / 17) < 1e-3


async def test_artifacts_are_append_only_idempotent_and_closed_when_the_run_ends(
    database: Database, make_user: MakeUser
) -> None:
    store = PostgresOrchestrationStore(database)
    user = await make_user()
    case_id = (await insert_case(database, user))["case"]
    run_id, _ = await store.create_run(
        user.user_id, case_id, "key-integration-2", "second_opinion", ["only_stage"]
    )
    first, new = await store.put_artifact(run_id, "stage", "only_stage", "stage_result.v1", "ok", {"n": 1})
    second, new2 = await store.put_artifact(run_id, "stage", "only_stage", "stage_result.v1", "ok", {"n": 2})
    assert new and not new2 and second.payload == {"n": 1} and first.key == "only_stage"
    assert (
        await store.load_case_inputs(run_id) is not None
    )  # the system path can read the case while it is active
    await store.finish_run(run_id, "complete", None, [])
    assert await store.load_case_inputs(run_id) is None  # ... and loses that access when the run ends
    with pytest.raises(Exception):  # noqa: B017  (RLS refuses the insert: the run is no longer active)
        await store.put_artifact(run_id, "other", "-", "x.v1", "ok", {})


async def test_the_owner_reads_their_artifacts_and_another_user_does_not(
    database: Database, make_user: MakeUser
) -> None:
    store = PostgresOrchestrationStore(database)
    owner, other = await make_user(), await make_user()
    case_id = (await insert_case(database, owner))["case"]
    run_id, _ = await store.create_run(
        owner.user_id, case_id, "key-integration-3", "case_analysis", ["s_one"]
    )
    await store.put_artifact(run_id, "report", "-", "report.v2", "ok", {"hello": "world"})
    sql = text("select count(*) from public.analysis_artifacts where run_id = :r")
    async with database.user_session(owner) as conn:
        assert (await conn.execute(sql, {"r": run_id})).scalar_one() == 1
    async with database.user_session(other) as conn:
        assert (await conn.execute(sql, {"r": run_id})).scalar_one() == 0


async def test_progress_is_weighted_by_stage_time_and_never_goes_down(
    database: Database, make_user: MakeUser, admin: Admin
) -> None:
    """The one statement that writes a step also writes the run's progress; with weights it follows how long each stage
    takes, a stage with weight 0 adds nothing, and nothing (a lower recount, a late partial credit) lowers it."""
    weights = {"case_analysis": {"stage_01": 1, "stage_02": 3, "stage_03": 0, "stage_04": 6}}
    store = PostgresOrchestrationStore(database, progress_weights=weights)
    user = await make_user()
    case_id = (await insert_case(database, user))["case"]
    stages = ["stage_01", "stage_02", "stage_03", "stage_04"]
    run_id, _ = await store.create_run(user.user_id, case_id, "key-weighted-1", "case_analysis", stages, 3)

    async def progress() -> float:
        rows = await admin("select progress from public.workflow_runs where id = :r", {"r": run_id})
        return float(rows[0]["progress"])

    await store.set_step(run_id, "stage_02", "done")
    assert abs(await progress() - 0.3) < 1e-3  # 3 of 10, not 1 of 4
    await store.set_step(run_id, "stage_03", "skipped")  # weight 0: the bar does not move
    assert abs(await progress() - 0.3) < 1e-3
    await store.raise_progress(run_id, 0.5)  # a specialist finished: partial credit
    assert abs(await progress() - 0.5) < 1e-3
    await store.set_step(run_id, "stage_01", "done")  # the recount is 0.4: lower than 0.5, so it stays
    assert abs(await progress() - 0.5) < 1e-3
    await store.raise_progress(run_id, 0.2)  # never lowered
    assert abs(await progress() - 0.5) < 1e-3
    await store.raise_progress(run_id, 7)  # never to 1: only finishing the run does that
    assert abs(await progress() - 0.99) < 1e-3
    await store.set_step(run_id, "stage_04", "done")
    assert abs(await progress() - 1.0) < 1e-3
    await store.finish_run(run_id, "complete", None, [])
    await store.raise_progress(run_id, 0.1)  # a finished run is left alone
    assert abs(await progress() - 1.0) < 1e-3
