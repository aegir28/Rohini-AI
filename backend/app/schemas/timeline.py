"""Timeline for the person: dated events, gaps and checks (`TimelineDataSchema`).

Built from the evidence layer's timeline (`docintel/timeline.py`) without losing honesty: a month, a year, a
range or an approximate date is `month` or `approx` (never shown as an exact day), a conflict is carried
on the event, and a finding with no readable date is a gap, never placed on the line."""

from typing import Literal

from .common import Id, IsoDate, WireModel


class TimelineEvent(WireModel):
    id: Id
    date: IsoDate
    precision: Literal["day", "month", "approx"]
    title: str
    detail: str
    fact_id: Id
    conflict: str | None = None


class TimelineGap(WireModel):
    id: Id
    after_event_id: Id
    text: str


class TimelineData(WireModel):
    events: list[TimelineEvent]
    gaps: list[TimelineGap]
    checks: list[str]
