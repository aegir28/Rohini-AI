"""Portable short dates: `%-d` is not understood by strftime on Windows, so the day is formatted by hand."""

from datetime import date


def day_month(d: date) -> str:
    return f"{d.day} {d:%b}"


def day_month_year(d: date) -> str:
    return f"{d.day} {d:%b %Y}"
