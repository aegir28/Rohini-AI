"""The admin Must-not-miss tab against migration 20261207000001_must_not_miss_reviews.sql."""

import re
from pathlib import Path

from app.api import admin
from app.casemodel import registries

ROOT = Path(__file__).resolve().parents[3]
SQL = (ROOT / "supabase" / "migrations" / "20261207000001_must_not_miss_reviews.sql").read_text()
ITEM_KEY = re.compile(r"^[A-Za-z0-9_.+ -]{1,120}$")  # the admin route's `item` pattern


def names_in_sql() -> set[str]:
    clause = re.search(r"check \(registry in \(([^)]*)\)\)", SQL)
    assert clause is not None
    return set(re.findall(r"'(\w+)'", clause.group(1)))


def test_the_migration_admits_must_not_miss_and_the_admin_route_accepts_the_same_names() -> None:
    names = names_in_sql()
    assert "must_not_miss" in names
    route = next(
        r for r in admin.router.routes if getattr(r, "path", "").endswith("/registries/{registry}/{item}")
    )
    pattern = route.dependant.path_params[0].field_info.metadata[0].pattern  # type: ignore[attr-defined]
    assert set(re.findall(r"\w+", pattern)) == names


def test_every_must_not_miss_item_the_tab_lists_can_be_reviewed() -> None:
    items = registries.review_items()["must_not_miss"]
    assert items, "the tab lists the rules and the critical results"
    keys = [i["key"] for i in items]
    assert len(keys) == len(set(keys)), "a review is stored per (registry, item), so keys are unique"
    assert all(ITEM_KEY.match(k) for k in keys), [k for k in keys if not ITEM_KEY.match(k)]
    assert all(i["status"] in {"draft", "approved"} for i in items), (
        "the review status check allows only these"
    )
    assert {"chest_pain", "sudden_breathlessness"} <= set(keys), "the pgTAP test's own item is listed"
