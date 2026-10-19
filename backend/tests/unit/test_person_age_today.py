"""A person's age shown to the app is TODAY's: a told age moves on with time and a date of birth is worked out.
(The case snapshot is separate: it freezes the age at the time of the case.)"""

from datetime import UTC, date, datetime, timedelta
from typing import Any

from app.services.people import _out, snapshot_of


def row(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {
        "id": "7b1f0e0e-1111-4111-8111-111111111111",
        "display_name": "Me",
        "relation": "self",
        "created_at": datetime(2026, 1, 1, tzinfo=UTC),
        "sex": "M",
        "date_of_birth": None,
        "age_years": 30,
        "age_months": None,
        "age_updated_at": datetime.now(UTC),
        "pregnancy_status": None,
        "consent_basis": None,
        "consented_at": None,
    }
    return base | over


def test_a_told_age_moves_on_by_itself() -> None:
    told_long_ago = datetime.now(UTC) - timedelta(days=400)
    assert _out(row(age_updated_at=told_long_ago)).age_years == 31
    assert _out(row()).age_years == 30


def test_a_date_of_birth_gives_the_current_age() -> None:
    today = date.today()
    born = date(today.year - 40, 1, 1)
    assert _out(row(date_of_birth=born, age_years=None, age_updated_at=None)).age_years in (39, 40)


def test_a_baby_shows_months_and_an_adult_does_not() -> None:
    baby = _out(row(age_years=0, age_months=5))
    assert (baby.age_years, baby.age_months) == (0, 5)
    assert _out(row()).age_months is None


def test_no_age_stays_absent() -> None:
    p = _out(row(age_years=None, age_updated_at=None, sex=None))
    assert p.age_years is None and p.sex is None


def test_the_case_snapshot_still_uses_the_same_moved_on_age() -> None:
    told_long_ago = datetime.now(UTC) - timedelta(days=400)
    assert snapshot_of(row(age_updated_at=told_long_ago)).age_years == 31
