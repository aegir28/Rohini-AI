"""Family members, the pure parts: the snapshot taken from a person, age groups, and the request validation."""

from datetime import UTC, date, datetime

import pytest
from pydantic import ValidationError

from app.core.errors import AppError
from app.schemas.people import NewPerson, PersonPatch, parse_dob
from app.services.people import age_group_for, age_in_months, snapshot_of

TODAY = date(2026, 10, 20)
CONSENT = {"accepted": True, "version": "family-v1"}


def row(**over: object) -> dict[str, object]:
    return {
        "sex": "M",
        "date_of_birth": None,
        "age_years": 71,
        "age_months": None,
        "age_updated_at": None,
        "pregnancy_status": None,
    } | over


def test_age_comes_from_the_date_of_birth_when_there_is_one() -> None:
    assert snapshot_of(row(date_of_birth=date(1955, 10, 20), age_years=None), TODAY).age_years == 71
    assert (
        snapshot_of(row(date_of_birth=date(1955, 10, 21), age_years=None), TODAY).age_years == 70
    )  # birthday tomorrow


def test_an_approximate_age_moves_on_with_the_time_since_it_was_told() -> None:
    told = datetime(2025, 10, 1, tzinfo=UTC)
    assert snapshot_of(row(age_years=40, age_updated_at=told), TODAY).age_years == 41
    assert snapshot_of(row(age_years=40, age_updated_at=None), TODAY).age_years == 40


def test_an_infant_keeps_months_and_a_newborn_is_a_newborn() -> None:
    baby = snapshot_of(row(sex="F", age_years=0, age_months=7), TODAY)
    assert (baby.age_years, baby.age_months, baby.age_group) == (0, 7, "infant")
    assert snapshot_of(row(sex="F", age_years=0, age_months=0), TODAY).age_group == "newborn"
    assert snapshot_of(row(age_years=6), TODAY).age_months is None


@pytest.mark.parametrize(
    ("months", "group"),
    [
        (0, "newborn"),
        (1, "infant"),
        (11, "infant"),
        (12, "child"),
        (143, "child"),
        (144, "adolescent"),
        (215, "adolescent"),
        (216, "adult"),
        (65 * 12 - 1, "adult"),
        (65 * 12, "older_adult"),
    ],
)
def test_age_groups(months: int, group: str) -> None:
    assert age_group_for(months) == group


def test_pregnancy_is_kept_only_for_women_and_never_invented() -> None:
    assert (
        snapshot_of(row(sex="F", age_years=28, pregnancy_status="pregnant"), TODAY).pregnancy_status
        == "pregnant"
    )
    assert snapshot_of(row(sex="M", pregnancy_status="pregnant"), TODAY).pregnancy_status is None
    assert snapshot_of(row(sex="F", age_years=28), TODAY).pregnancy_status is None


def test_a_person_without_an_age_or_sex_cannot_start_a_case() -> None:
    with pytest.raises(AppError) as err:
        snapshot_of(row(age_years=None), TODAY)
    assert err.value.status_code == 422
    with pytest.raises(AppError):
        snapshot_of(row(sex=None), TODAY)


def new(**over: object) -> dict[str, object]:
    return {
        "display_name": " Papa ",
        "relation": "parent",
        "sex": "M",
        "age_years": 71,
        "consent": CONSENT,
    } | over


def test_a_new_person_needs_the_tick_a_known_relation_and_an_age_or_birth_date() -> None:
    assert NewPerson.model_validate(new()).display_name == "Papa"
    for bad in (
        new(consent={"accepted": False, "version": "family-v1"}),
        new(relation="self"),
        new(relation="cousin"),
        new(age_years=None),
        new(date_of_birth="1950-01-01"),
        new(age_years=None, date_of_birth="2999-01-01"),
        new(age_years=None, date_of_birth="1950-02-31"),
        new(display_name="   "),
        new(display_name="x" * 41),
        new(age_months=3, age_years=None, date_of_birth="1950-01-01"),
        new(pregnancy_status="pregnant"),
        new(unknown_field=1),
    ):
        with pytest.raises(ValidationError):
            NewPerson.model_validate(bad)
    no_consent = new()
    del no_consent["consent"]
    with pytest.raises(ValidationError):
        NewPerson.model_validate(no_consent)


def test_a_change_must_change_something_and_not_mix_birth_date_with_age() -> None:
    assert PersonPatch.model_validate({"display_name": "Papa ji"}).display_name == "Papa ji"
    for bad in (
        {},
        {"date_of_birth": "1950-01-01", "age_years": 70},
        {"age_months": 3},
        {"relation": "self"},
    ):
        with pytest.raises(ValidationError):
            PersonPatch.model_validate(bad)


def test_parse_dob_refuses_the_impossible() -> None:
    assert parse_dob("1950-06-15") == date(1950, 6, 15)
    for bad in ("1899-12-31", "2999-01-01", "2026-13-01"):
        with pytest.raises(ValueError):
            parse_dob(bad)
