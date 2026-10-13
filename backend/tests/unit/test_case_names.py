"""Distinct case names: suggestion from the person's own words, renaming, duplicates, persistence and the
case-to-report association. Offline: the case table is an in-memory stand-in for the repository functions."""

import uuid
from contextlib import asynccontextmanager
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest

from app.auth.dependencies import CurrentUser
from app.core.errors import AppError
from app.db import cases as case_repo
from app.schemas.case_api import NewCaseInput, RenameCaseInput
from app.services.case_title import NEUTRAL_TITLE, clean_title, distinct_title, suggest_title
from app.services.cases import CaseService

pytestmark = pytest.mark.anyio

# ── suggestion ─────────────────────────────────────────────────────────────────────────────────────


def test_a_title_comes_from_what_the_person_wrote() -> None:
    text = "I fell off my bike last week and my finger is broken. I need a follow-up after the cast."
    assert suggest_title(text) == "Bike Accident — Finger Fracture Follow-up"


def test_too_little_information_gives_a_neutral_name() -> None:
    assert suggest_title("Please help me understand things.") == NEUTRAL_TITLE
    assert suggest_title("hello", "My case") == NEUTRAL_TITLE


def test_a_doubted_or_negated_condition_is_never_stated_as_a_finding() -> None:
    assert suggest_title("I think my finger might be broken") == "Finger Concern"
    assert suggest_title("There was no fracture but my wrist is swollen after a fall") == "Fall — Wrist Pain"
    for text in ("maybe a fracture of my wrist", "I am worried it is broken, my arm hurts"):
        assert "Fracture" not in suggest_title(text), text


def test_a_title_never_carries_names_dates_of_birth_or_numbers() -> None:
    text = (
        "My name is Priya Nair, born 14/03/1971, phone 9876543210, I have diabetes and high blood pressure."
    )
    title = suggest_title(text)
    assert title == "Diabetes"
    for leaked in ("priya", "nair", "1971", "9876", "14/03"):
        assert leaked not in title.lower()


def test_a_chosen_label_is_used_only_when_nothing_better_is_known() -> None:
    assert (
        suggest_title("Something is bothering me.", "Understanding my treatment")
        == "Understanding my treatment"
    )
    assert (
        suggest_title("my knee is sore after running, a sports injury", "My case")
        == "Sports Injury — Knee Pain"
    )


def test_a_title_is_short() -> None:
    assert len(suggest_title("fell off my bike, finger fracture follow-up " * 20)) <= 80


# ── distinct names ─────────────────────────────────────────────────────────────────────────────────

D = date(2026, 10, 11)


def test_a_new_title_is_kept_as_it_is() -> None:
    assert distinct_title("Knee Pain", ["Wrist Pain"], created=D, code="AC-AAAA") == "Knee Pain"


def test_a_repeated_title_gets_a_short_date_then_the_code() -> None:
    first = distinct_title("Knee Pain", ["Knee Pain"], created=D, code="AC-AAAA")
    assert first == "Knee Pain (11 Oct)"
    second = distinct_title("Knee Pain", ["Knee Pain", first], created=D, code="AC-BBBB")
    assert second == "Knee Pain (11 Oct, AC-BBBB)"


def test_comparison_ignores_case_and_spacing() -> None:
    assert distinct_title("knee  pain", ["Knee Pain"], created=D, code="AC-AAAA") != "knee  pain"


def test_clean_title_collapses_spaces_and_control_characters() -> None:
    assert clean_title("  My \x00 knee\n\tcase  ") == "My knee case"
    assert len(clean_title("x" * 500)) <= 80


# ── service: create, rename, persistence, association ──────────────────────────────────────────────


def FakeUser() -> CurrentUser:  # noqa: N802
    return CurrentUser(uuid.uuid4())


class FakeAudit:
    def __init__(self) -> None:
        self.actions: list[Any] = []

    async def record_completed(self, action: Any, **_: Any) -> None:
        self.actions.append(action)


class FakeDatabase:
    @asynccontextmanager
    async def user_session(self, _user: Any):  # type: ignore[no-untyped-def]
        yield object()


class Table:
    """The cases table and one report per case, standing in for the repository and the results store."""

    def __init__(self) -> None:
        self.rows: dict[uuid.UUID, case_repo.CaseRow] = {}
        self.owner: dict[uuid.UUID, uuid.UUID] = {}
        self.report_of: dict[uuid.UUID, str] = {}
        self.clock = datetime(2026, 10, 11, 9, tzinfo=UTC)

    def install(self, monkeypatch: pytest.MonkeyPatch) -> None:
        async def create_case(_c: Any, owner: uuid.UUID, **kw: Any) -> uuid.UUID:
            case_id = uuid.uuid4()
            self.rows[case_id] = case_repo.CaseRow(
                id=case_id,
                code=f"AC-{len(self.rows):04d}",
                title=kw["title"] if kw["title"] is not None else kw["intent"],
                concern=kw["concern"],
                proposed_treatment=kw["proposed_treatment"],
                status="awaiting_upload",
                updated_at=self.clock,
                age_years=kw["age_years"],
                sex=kw["sex"],
                document_count=0,
                run_id=None,
                created_at=self.clock,
            )
            self.owner[case_id] = owner
            self.report_of[case_id] = f"report of {case_id}"
            return case_id

        async def get_case(_c: Any, owner: uuid.UUID, case_id: uuid.UUID) -> case_repo.CaseRow | None:
            return self.rows.get(case_id) if self.owner.get(case_id) == owner else None

        async def other_titles(_c: Any, owner: uuid.UUID, exclude: uuid.UUID | None = None) -> list[str]:
            return [
                r.title
                for i, r in self.rows.items()
                if self.owner[i] == owner and i != exclude and r.title is not None
            ]

        async def update_title(
            _c: Any, owner: uuid.UUID, case_id: uuid.UUID, title: str, source: str = "user"
        ) -> bool:
            if self.owner.get(case_id) != owner:
                return False
            self.rows[case_id] = replace(self.rows[case_id], title=title)
            return True

        async def list_cases(_c: Any, owner: uuid.UUID) -> list[case_repo.CaseRow]:
            return [r for i, r in self.rows.items() if self.owner[i] == owner]

        for fn in (create_case, get_case, other_titles, update_title, list_cases):
            monkeypatch.setattr(case_repo, fn.__name__, fn)


@pytest.fixture
def table(monkeypatch: pytest.MonkeyPatch) -> Table:
    t = Table()
    t.install(monkeypatch)
    return t


def uid(case: Any) -> uuid.UUID:
    return uuid.UUID(case.id)


def service() -> tuple[CaseService, FakeAudit]:
    audit = FakeAudit()
    return CaseService(FakeDatabase(), audit, None), audit  # type: ignore[arg-type]


def new(concern: str, intent: str | None = None) -> NewCaseInput:
    extra = {"intent": intent} if intent else {}
    return NewCaseInput.model_validate({"concern": concern, "age_years": 40, "sex": "F", **extra})


BIKE = "I fell off my bike and broke my finger. This is a follow-up."


async def test_a_new_case_gets_a_suggested_readable_name(table: Table) -> None:
    svc, _ = service()
    created = await svc.create(FakeUser(), new(BIKE), client_ip=None)
    assert created.title == "Bike Accident — Finger Fracture Follow-up"
    assert created.code.startswith("AC-") and str(created.id) != created.title  # the id stays separate


async def test_similar_cases_of_one_person_stay_distinguishable(table: Table) -> None:
    svc, _ = service()
    user = FakeUser()
    a = await svc.create(user, new(BIKE), client_ip=None)
    b = await svc.create(user, new(BIKE), client_ip=None)
    c = await svc.create(user, new(BIKE), client_ip=None)
    titles: list[str] = [a.title or "", b.title or "", c.title or ""]
    assert len(set(titles)) == 3 and titles[0] == "Bike Accident — Finger Fracture Follow-up"
    assert titles[1].startswith(titles[0]) and "(11 Oct)" in titles[1]
    assert a.id != b.id != c.id


async def test_another_persons_identical_title_is_not_a_collision(table: Table) -> None:
    svc, _ = service()
    one = await svc.create(FakeUser(), new(BIKE), client_ip=None)
    two = await svc.create(FakeUser(), new(BIKE), client_ip=None)
    assert one.title == two.title  # names are only compared within one person's cases


async def test_a_case_without_enough_information_is_neutral_and_never_a_diagnosis(table: Table) -> None:
    svc, _ = service()
    created = await svc.create(FakeUser(), new("I would like some help please."), client_ip=None)
    assert created.title == NEUTRAL_TITLE


async def test_rename_changes_only_the_name_and_persists(table: Table) -> None:
    svc, audit = service()
    user = FakeUser()
    created = await svc.create(user, new(BIKE), client_ip=None)
    renamed = await svc.rename(
        user, uid(created), RenameCaseInput(title="  Dad's   finger  "), client_ip=None
    )
    assert renamed.title == "Dad's finger"
    assert (renamed.id, renamed.code, renamed.concern) == (created.id, created.code, created.concern)
    again = await svc.get(user, uid(created))
    listed = await svc.list(user)
    assert again.title == "Dad's finger" and [c.title for c in listed] == ["Dad's finger"]
    assert audit.actions  # a rename is audited


async def test_renaming_to_the_same_name_as_another_case_is_made_distinct(table: Table) -> None:
    svc, _ = service()
    user = FakeUser()
    a = await svc.create(user, new(BIKE), client_ip=None)
    b = await svc.create(user, new("My knee hurts after a fall."), client_ip=None)
    renamed = await svc.rename(user, uid(b), RenameCaseInput(title=a.title or ""), client_ip=None)
    assert renamed.title != a.title and (renamed.title or "").startswith(a.title or "")
    # renaming a case to the name it already has changes nothing
    same = await svc.rename(user, uid(b), RenameCaseInput(title=renamed.title or ""), client_ip=None)
    assert same.title == renamed.title


async def test_nobody_can_rename_another_persons_case(table: Table) -> None:
    svc, _ = service()
    created = await svc.create(FakeUser(), new(BIKE), client_ip=None)
    with pytest.raises(AppError) as exc:
        await svc.rename(FakeUser(), uid(created), RenameCaseInput(title="Mine now"), client_ip=None)
    assert exc.value.status_code == 404
    assert table.rows[uid(created)].title == "Bike Accident — Finger Fracture Follow-up"


async def test_a_blank_name_is_refused() -> None:
    with pytest.raises(ValueError):
        RenameCaseInput(title="   ")


async def test_a_name_belongs_to_the_case_not_to_a_report(table: Table) -> None:
    """The report is found by the case id. Two similarly named cases keep their own reports, and a rename moves
    neither the id nor the report."""
    svc, _ = service()
    user = FakeUser()
    a = await svc.create(user, new(BIKE), client_ip=None)
    b = await svc.create(user, new(BIKE), client_ip=None)
    report_a, report_b = table.report_of[uid(a)], table.report_of[uid(b)]
    await svc.rename(user, uid(a), RenameCaseInput(title=b.title or ""), client_ip=None)
    assert table.report_of[uid(a)] == report_a and table.report_of[uid(b)] == report_b
    assert report_a != report_b and (await svc.get(user, uid(a))).id == a.id


def test_a_created_at_date_is_used_for_the_suffix() -> None:
    later = (datetime(2026, 10, 11, tzinfo=UTC) + timedelta(days=3)).date()
    assert distinct_title("Knee Pain", ["Knee Pain"], created=later, code="AC-1") == "Knee Pain (14 Oct)"
