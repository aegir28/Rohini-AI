"""The wire contract of the family-members endpoints. Optional means ABSENT (never null).

A person is the owner ("self") or someone the owner looks after. Names are labels the owner types for their own use
("Papa"); they stay in the owner's account and never reach the analysis pipeline."""

import re
from datetime import date
from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator

from app.schemas.common import Id, Sex, WireModel

OtherRelation = Literal["parent", "spouse", "child", "sibling", "other"]
Relation = Literal["self", "parent", "spouse", "child", "sibling", "other"]
Pregnancy = Literal["pregnant", "not_pregnant", "unknown"]
ConsentBasis = Literal["permission", "guardian"]
DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]
Dob = Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{2}-\d{2}$")]
# The version of the words the person ticked ("I have this person's permission ..."), stored with the time.
ConsentVersion = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9._-]{1,40}$")]
ADULT_AGE = 18
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def parse_dob(value: str) -> date:
    d = date.fromisoformat(value)  # ValueError on 2026-02-31 and the like
    if d > date.today() or d < date(1900, 1, 1):
        raise ValueError("date of birth out of range")
    return d


class PersonConsent(WireModel):
    """The tick. `accepted` must be true; whether it means permission or guardianship follows from the person's age."""

    accepted: Literal[True]
    version: ConsentVersion


class NewPerson(WireModel):
    display_name: DisplayName
    relation: OtherRelation
    sex: Sex
    date_of_birth: Dob | None = None
    age_years: Annotated[int, Field(ge=0, le=120)] | None = None
    age_months: Annotated[int, Field(ge=0, le=11)] | None = None
    pregnancy_status: Pregnancy | None = None
    consent: PersonConsent

    @model_validator(mode="after")
    def _age_or_birth_date(self) -> "NewPerson":
        if (self.date_of_birth is None) == (self.age_years is None):
            raise ValueError("give a date of birth or an age, not both and not neither")
        if self.date_of_birth is not None:
            parse_dob(self.date_of_birth)
        if self.age_months is not None and self.age_years is None:
            raise ValueError("months need years")
        if self.pregnancy_status is not None and self.sex == "M":
            raise ValueError("pregnancy status does not apply")
        return self


class PersonPatch(WireModel):
    display_name: DisplayName | None = None
    sex: Sex | None = None
    date_of_birth: Dob | None = None
    age_years: Annotated[int, Field(ge=0, le=120)] | None = None
    age_months: Annotated[int, Field(ge=0, le=11)] | None = None
    pregnancy_status: Pregnancy | None = None

    @model_validator(mode="after")
    def _consistent(self) -> "PersonPatch":
        if self.date_of_birth is not None:
            parse_dob(self.date_of_birth)
            if self.age_years is not None or self.age_months is not None:
                raise ValueError("give a date of birth or an age, not both")
        if self.age_months is not None and self.age_years is None:
            raise ValueError("months need years")
        if not self.model_fields_set:
            raise ValueError("nothing to change")
        return self


class Person(WireModel):
    id: Id
    display_name: str
    relation: Relation
    is_self: bool
    created_at: str
    sex: Sex | None = None
    date_of_birth: str | None = None
    age_years: Annotated[int, Field(ge=0, le=120)] | None = None
    age_months: Annotated[int, Field(ge=0, le=11)] | None = None
    pregnancy_status: Pregnancy | None = None
    consent_basis: ConsentBasis | None = None
    consented_at: str | None = None


class PeopleList(WireModel):
    people: list[Person]
    # How many others one account may add, and how many more can still be added.
    max_others: Annotated[int, Field(ge=0)]
    slots_left: Annotated[int, Field(ge=0)]


class TrendPoint(WireModel):
    date: Dob
    value: float
    status: Literal["normal", "low", "high", "no_range", "not_classifiable"]
    case_id: Id


class TrendRange(WireModel):
    low: float | None = None
    high: float | None = None


class TrendChange(WireModel):
    absolute: float
    percent: float | None = None


class TrendSeries(WireModel):
    """One lab value measured on several dates across the person's reports."""

    name: str
    unit: str | None = None
    range: TrendRange | None = None  # the laboratory's own printed range, never a textbook one
    points: list[TrendPoint]
    change: TrendChange
    versus_printed_range: Literal["inside", "closer", "further", "same"] | None = None
    summary: str


class HistoryItem(WireModel):
    date: Dob
    label: str
    kind: Literal["event", "imaging", "test", "medicine", "symptom"]
    case_id: Id


class BookMedicine(WireModel):
    """A medicine as a record wrote it. `seen_on` is the date of the report that names it, not a claim that it is
    being taken now."""

    name: str
    case_id: Id
    seen_on: Dob
    frequency: str | None = None


class BookTest(WireModel):
    text: str
    case_id: Id


class BookToAsk(WireModel):
    case_id: Id
    title: str
    open: Annotated[int, Field(ge=1)]
    total: Annotated[int, Field(ge=1)]


class BookToCollect(WireModel):
    """A record worth asking a hospital or lab for (never medical advice)."""

    text: str
    kind: Literal["result", "prescription", "images", "report"]
    case_id: Id


class HealthBook(WireModel):
    """Everything one person's finished reports say about them, in one place (results only, never advice)."""

    reports_used: Annotated[int, Field(ge=0)]
    since: Dob | None = None
    trends: list[TrendSeries]
    history: list[HistoryItem]
    medicines: list[BookMedicine]
    pending_tests: list[BookTest]
    to_ask: list[BookToAsk]
    to_collect: list[BookToCollect]
