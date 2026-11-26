"""Mental-health cases: the urgent warning signs include self-harm (found missing by the Clinical Safety Case, H2)."""

import re

from app.casemodel import registries as r
from app.casemodel.report import seek_help_for


def test_a_mental_health_case_lists_self_harm_as_an_urgent_sign() -> None:
    signs = r.urgent_signs(["mental_health"])
    assert signs[0].startswith("thoughts of harming yourself")
    assert "ending your life" in signs[0]


def test_the_mental_health_urgent_text_uses_only_known_numbers_and_stays_draft() -> None:
    entry = r.red_flags()["types"]["mental_health"]
    assert entry["status"] == "draft" and "needs doctor review before any claim" in entry["reviewer_note"]
    (extra,) = r.urgent_extras(["mental_health"])
    assert "local emergency number" in extra and "nearest hospital" in extra
    # Only numbers already in the repo (112, and Tele-MANAS 14416 shown by the chat): none is invented here.
    assert set(re.findall(r"\d{3,}", extra)) <= {"112", "14416"}


def test_other_case_types_get_no_extra_urgent_text() -> None:
    assert r.urgent_extras(["infection"]) == []
    assert r.urgent_extras(["general"]) == []
    assert r.urgent_extras(["heart"]) == []


def test_the_report_seek_help_line_keeps_the_self_harm_text_even_when_signs_are_capped() -> None:
    text = seek_help_for(["infection", "mental_health"])["en"]
    assert "nearest hospital" in text and "14416" in text
    assert "14416" not in seek_help_for(["infection"])["en"]


def test_the_review_list_shows_the_reviewer_note() -> None:
    rows = {row["key"]: row for row in r.review_items()["red_flags"]}
    assert rows["mental_health"]["status"] == "draft"
    assert "needs doctor review" in rows["mental_health"]["watch"]


def test_mental_health_case_type_points_to_its_own_list() -> None:
    assert r.case_type("mental_health")["urgent"] == "mental_health"
    assert r.case_type("mental_health")["status"] == "draft"
