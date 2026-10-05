"""The longitudinal timeline, built only from normalised facts.

Chronological where the documents allow it, honest where they do not: an approximate date stays approximate,
a month or a range keeps its span, a fact with no readable date goes to `undated` (never placed by guesswork),
and two documents that give different dates for the same event are both kept and flagged. Every event lists
the fact ids it came from, so any line can be followed back to a page.
"""

from collections import defaultdict
from collections.abc import Sequence

from app.docintel.dates import DocDate
from app.docintel.normalize import FactConflict, NormalizedFact
from app.schemas.common import Id, NonEmpty, WireModel


class TimelineEvent(WireModel):
    id: Id
    fact_ids: list[Id]
    title: NonEmpty
    category: NonEmpty
    date: DocDate
    group: Id | None = (
        None  # events on the same exact day share a group (one visit, as far as the records show)
    )
    conflicts: list[Id]  # ids of the conflicts this event is part of
    uncertain: bool  # approximate date, not an exact day, or conflicting dates


class Timeline(WireModel):
    events: list[TimelineEvent]  # dated, oldest first
    undated: list[TimelineEvent]  # no readable date; kept, never placed


def build_timeline(facts: Sequence[NormalizedFact], conflicts: Sequence[FactConflict] = ()) -> Timeline:
    """One event per fact (no merging: two facts are two events), ordered by start then end then id."""
    date_conflicts = {c.id for c in conflicts if c.kind == "date"}
    events: list[TimelineEvent] = []
    for f in facts:
        if not f.verified and f.extraction.provenance != "unchecked":
            continue
        involved = list(f.conflicts)
        events.append(
            TimelineEvent(
                id=f"tl_{f.fact_id}",
                fact_ids=[f.fact_id],
                title=f.label[:120],
                category=f.category,
                date=f.date,
                conflicts=involved,
                uncertain=(
                    f.date.uncertain
                    or f.date.precision in ("month", "year", "range")
                    or any(c in date_conflicts for c in involved)
                ),
            )
        )
    dated = sorted(
        (e for e in events if e.date.known),
        key=lambda e: (e.date.start or "", e.date.end or "", e.id),
    )
    undated = sorted((e for e in events if not e.date.known), key=lambda e: e.id)
    days: dict[str, list[int]] = defaultdict(list)
    for i, e in enumerate(dated):
        if e.date.precision == "day" and e.date.start:
            days[e.date.start].append(i)
    for day, idx in days.items():
        if len(idx) > 1:
            for i in idx:
                dated[i] = dated[i].model_copy(update={"group": f"day_{day}"})
    return Timeline(events=dated, undated=undated)
