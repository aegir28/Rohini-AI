"""The administrator's accuracy and clinical-review functions, through the real system login."""

import uuid

import pytest

from app.db.database import Database
from app.metrics import admin as m

pytestmark = pytest.mark.anyio


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


async def test_a_registry_item_is_approved_and_put_back_to_draft(database: Database) -> None:
    me = uuid.uuid4()
    await m.set_registry_review(database, "medicines", "paracetamol", "approved", me, "checked")
    rows = [r for r in await m.list_registry_reviews(database, "medicines") if r["item"] == "paracetamol"]
    assert rows and rows[0]["status"] == "approved" and rows[0]["note"] == "checked"
    await m.set_registry_review(database, "medicines", "paracetamol", "draft", me, None)
    rows = [r for r in await m.list_registry_reviews(database, "medicines") if r["item"] == "paracetamol"]
    assert len(rows) == 1 and rows[0]["status"] == "draft"


async def test_ratings_are_stored_one_per_rater_and_show_in_the_dashboard(database: Database) -> None:
    me, run = uuid.uuid4(), uuid.uuid4()
    first = await m.add_sample_rating(
        database, me, run_id=run, case_id=None, rating="minor_error", comment="wording"
    )
    again = await m.add_sample_rating(database, me, run_id=run, case_id=None, rating="correct", comment=None)
    assert first == again  # the same rater changes the rating, never adds a second one
    listed = [r for r in await m.list_sample_ratings(database) if r["run_id"] == str(run)]
    assert len(listed) == 1 and listed[0]["rating"] == "correct"
    assert await m.mark_sample_rating(database, first, "regression_drafted", "SEVO-REG-X-001")
    dash = await m.read_accuracy_dashboard(database, 30)
    assert set(dash) == {"runs", "ratings"} and any(r["rating"] == "correct" for r in dash["ratings"])


async def test_the_sample_queue_offers_only_unrated_synthetic_reports(database: Database, admin) -> None:  # type: ignore[no-untyped-def]
    # a real person's report (no synthetic flag) is never offered
    assert all(q["title"] != "A real person's report" for q in await m.read_sample_queue(database, 20))
