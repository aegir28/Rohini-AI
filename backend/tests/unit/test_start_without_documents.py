"""A standard review may start from the person's own words; a second-opinion comparison still needs a document."""

import uuid
from datetime import UTC, datetime

from app.db.cases import CaseRow
from app.orchestration.starter import has_written_description


def case(concern: str, treatment: str | None = None) -> CaseRow:
    return CaseRow(
        id=uuid.uuid4(),
        code="SV-1",
        title=None,
        concern=concern,
        proposed_treatment=treatment,
        status="awaiting_upload",
        updated_at=datetime.now(UTC),
        age_years=40,
        sex="female",
        document_count=0,
        run_id=None,
    )


def test_a_real_written_description_is_enough_to_start() -> None:
    assert has_written_description(case("I feel tired all the time and have mild headaches."))


def test_a_one_word_description_is_not() -> None:
    assert not has_written_description(case("tired"))


def test_the_suggested_treatment_counts_toward_the_minimum() -> None:
    assert has_written_description(case("tired", "Start a new tablet every day."))
