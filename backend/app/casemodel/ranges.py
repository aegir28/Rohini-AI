"""Which range a result is judged against, and whether it is normal, high or low. Always code, never the model.

1. The range the laboratory printed (read by the text parser, or found on the result's own line) always wins.
2. Without one, the reviewed usual range for that test (age and sex aware; the widest adult range when they are not
   stated), said as "compared with usual ranges".
3. A word result ("NEGATIVE") or an index with the lab's own interpretation (NS1 index 0.32 + NEGATIVE) is judged by
   that interpretation.
4. Otherwise there is no range and nothing is judged: a value is never called normal without a range."""

from dataclasses import dataclass
from typing import Literal, cast

from app.casemodel import labs, registries

_GLUCOSE_FASTING = ("fasting", "fbs", "fbg", "before food", "before meal")
_GLUCOSE_PP = ("post", "pp", "random", "rbs", "after food", "after meal", "2 hr", "2hr")


@dataclass(frozen=True)
class Resolved:
    text: str | None
    low: float | None
    high: float | None
    source: Literal["printed", "usual", "none"]
    status: Literal["normal", "low", "high", "no_range"]
    interpretation: Literal["negative", "positive"] | None


def _glucose_key(context: str) -> str | None:
    low = context.lower()
    if any(w in low for w in _GLUCOSE_PP):
        return "glucose_pp"
    if any(w in low for w in _GLUCOSE_FASTING):
        return "glucose_fasting"
    return None


def usual_for(
    label: str, value: float, unit: str | None, context: str, age: float | None, sex: str | None
) -> tuple[str | None, float | None, float | None]:
    """(analyte key, low, high) in the unit the value is written in, or (None, None, None) when there is none."""
    key = registries.lab_analyte(label)
    if key is None:
        return None, None, None
    if key in ("glucose_fasting", "glucose_pp"):
        key = _glucose_key(context) or key
    got = registries.usual_range(key, age, sex)
    if got is None:
        return None, None, None
    lo, hi, reg_unit, _status = got
    # blood counts: compare in one unit (per microlitre) and write the range in the value's own unit
    value_ul = labs.per_ul(value, unit)
    if value_ul is not None and reg_unit.startswith("per"):
        factor = labs.per_ul(1.0, unit) or 1.0
        return key, (lo / factor if lo is not None else None), (hi / factor if hi is not None else None)
    converted = registries.convert(key, value, unit)
    if converted is None:
        return None, None, None  # a unit we cannot convert: no guessing
    if unit and registries.canonical_unit(unit) and converted != value:
        # the value is in another unit: express the usual range in that unit
        ratio = value / converted if converted else 1.0
        return key, (lo * ratio if lo is not None else None), (hi * ratio if hi is not None else None)
    return key, lo, hi


def _judge(value: float, rng: labs.PrintedRange) -> Literal["normal", "low", "high", "no_range"]:
    return cast(Literal["normal", "low", "high", "no_range"], labs.status(value, rng))


def _fmt(x: float) -> str:
    """A range limit as a person reads it: 3.89, 4.5, 11000 (no float noise)."""
    return f"{round(x, 2) if abs(x) < 100 else round(x):g}"


def resolve(
    label: str,
    value: float | None,
    value_text: str | None,
    unit: str | None,
    printed: labs.PrintedRange | None,
    interp: str | None,
    context: str,
    age: float | None,
    sex: str | None,
    printed_flag: str | None = None,
) -> Resolved:
    word: Literal["negative", "positive"] | None = interp if interp in ("negative", "positive") else None  # type: ignore[assignment]
    if word is not None:
        # the lab's own word settles a word result and an index with a cut-off
        rng = printed
        return Resolved(
            rng.text if rng else None,
            rng.low if rng else None,
            rng.high if rng else None,
            "printed" if rng else "none",
            "normal" if word == "negative" else "high",
            word,
        )
    if value is None:
        return Resolved(None, None, None, "none", "no_range", None)
    if printed is not None and (printed.low is not None or printed.high is not None):
        return Resolved(printed.text, printed.low, printed.high, "printed", _judge(value, printed), None)
    key, lo, hi = usual_for(label, value, unit, context, age, sex)
    if key is not None and (lo is not None or hi is not None):
        if lo is not None and hi is not None:
            text = f"{_fmt(lo)}-{_fmt(hi)}"
        elif hi is not None:
            text = f"< {_fmt(hi)}"
        else:
            text = f"> {_fmt(lo or 0)}"
        rng = labs.PrintedRange(text, lo, hi)
        return Resolved(text, lo, hi, "usual", _judge(value, rng), None)
    return Resolved(None, None, None, "none", "no_range", None)
