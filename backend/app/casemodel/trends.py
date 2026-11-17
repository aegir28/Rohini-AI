"""One lab value across all of a person's reports, over months. Pure code over the visuals already stored in each
finished report; no model, no new reading of any document.

Each report carries (a) a result board for its newest lab date (`range_bullets`) and (b) a line for a value measured on
several dates inside that one report (`trend_line`). Putting those from every case of the same person together gives
what no single report can show: the same test months apart. A series needs at least two different dates.

The sentence beside a series says only what the numbers did and where they sit against the laboratory's PRINTED range.
It never says better or worse for the person, never a cause, never what to do: that is for their doctor."""

import re
from dataclasses import dataclass, field
from typing import Any

MIN_POINTS = 2
MAX_SERIES = 12
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}")  # the stored dates are ISO; anything else is not placed on a line


@dataclass(slots=True)
class Point:
    date: str
    value: float
    status: str  # normal | low | high | no_range | not_classifiable
    case_id: str


@dataclass(slots=True)
class Series:
    name: str
    unit: str | None
    low: float | None = None
    high: float | None = None
    points: list[Point] = field(default_factory=list)


def _key(name: str, unit: str | None) -> tuple[str, str]:
    return re.sub(r"\s+", " ", name.strip().lower()), (unit or "").strip().lower()


def collect(reports: list[tuple[str, dict[str, Any]]]) -> list[Series]:
    """`reports` are `(case_id, case_report payload)`, newest first. The newest report's value wins for a date
    that appears in more than one."""
    found: dict[tuple[str, str], Series] = {}
    seen: set[tuple[tuple[str, str], str]] = set()

    def add(
        name: str, unit: str | None, date: Any, value: Any, status: str, low: Any, high: Any, case_id: str
    ) -> None:
        if not isinstance(date, str) or not _DATE.match(date) or not isinstance(value, int | float):
            return
        if isinstance(value, bool):
            return
        k = _key(name, unit)
        day = date[:10]
        if (k, day) in seen:
            return
        seen.add((k, day))
        s = found.setdefault(k, Series(name=name.strip(), unit=unit))
        s.points.append(Point(day, float(value), status or "no_range", case_id))
        if s.low is None and isinstance(low, int | float):
            s.low = float(low)
        if s.high is None and isinstance(high, int | float):
            s.high = float(high)

    for case_id, report in reports:
        for spec in report.get("visuals") or []:
            data = spec.get("data") or {}
            if spec.get("type") == "range_bullets":
                for row in data.get("rows") or []:
                    add(
                        str(row.get("name") or ""),
                        row.get("unit"),
                        data.get("date"),
                        row.get("value"),
                        str(row.get("status") or ""),
                        row.get("low"),
                        row.get("high"),
                        case_id,
                    )
            elif spec.get("type") == "trend_line":
                band = spec.get("reference_band") or [None, None]
                name = str(spec.get("series", [{}])[0].get("label") or "") if spec.get("series") else ""
                for p in data.get("points") or []:
                    add(
                        name,
                        spec.get("unit"),
                        p.get("date"),
                        p.get("value"),
                        str(p.get("status") or ""),
                        band[0],
                        band[1],
                        case_id,
                    )
    out = []
    for s in found.values():
        if not s.name:
            continue
        s.points.sort(key=lambda p: p.date)
        if len(s.points) >= MIN_POINTS:
            out.append(s)
    out.sort(key=lambda s: (-len(s.points), s.name.lower()))
    return out[:MAX_SERIES]


def _distance(v: float, low: float | None, high: float | None) -> float:
    """How far a value sits outside the printed range (0 when inside or when there is no range)."""
    if low is not None and v < low:
        return low - v
    if high is not None and v > high:
        return v - high
    return 0.0


def describe(s: Series) -> dict[str, Any]:
    first, last = s.points[0], s.points[-1]
    delta = last.value - first.value
    pct = None if first.value == 0 else round(delta / abs(first.value) * 100, 1)
    unit = f" {s.unit}" if s.unit else ""
    move = "went up" if delta > 0 else "went down" if delta < 0 else "stayed the same"
    parts = [
        f"{s.name} {move} from {first.value:g} to {last.value:g}{unit} between {first.date} and {last.date}."
    ]
    toward = None
    if s.low is not None or s.high is not None:
        d0, d1 = _distance(first.value, s.low, s.high), _distance(last.value, s.low, s.high)
        if d0 == 0 and d1 == 0:
            parts.append("It was inside the laboratory's printed range both times.")
            toward = "inside"
        elif d1 == 0:
            parts.append("It is now inside the laboratory's printed range.")
            toward = "closer"
        elif d1 < d0:
            parts.append("It is still outside the laboratory's printed range, but closer to it than before.")
            toward = "closer"
        elif d1 > d0:
            parts.append("It is outside the laboratory's printed range, and further from it than before.")
            toward = "further"
        else:
            parts.append("It is outside the laboratory's printed range, about as far as before.")
            toward = "same"
    parts.append("Your doctor can tell you what this change means for you.")
    return {
        "name": s.name,
        "unit": s.unit,
        "range": None if s.low is None and s.high is None else {"low": s.low, "high": s.high},
        "points": [
            {"date": p.date, "value": p.value, "status": p.status, "case_id": p.case_id} for p in s.points
        ],
        "change": {"absolute": round(delta, 4), "percent": pct},
        "versus_printed_range": toward,
        "summary": " ".join(parts),
    }


def person_trends(reports: list[tuple[str, dict[str, Any]]]) -> list[dict[str, Any]]:
    return [describe(s) for s in collect(reports)]
