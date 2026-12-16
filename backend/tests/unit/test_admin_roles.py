"""Admin roles: viewer < reviewer < owner; the old owner list keeps working; a stranger is not an admin."""

import uuid

import pytest

from app.auth.roles import allowed, parse_roles, role_of
from app.core.config import Settings

# fixed ids: test names include them, and parallel workers (-n auto) must collect the same names
A, B, C, D = (uuid.UUID(f"00000000-0000-4000-8000-00000000000{n}") for n in range(1, 5))


def test_parse_and_levels() -> None:
    roles = parse_roles(f"{A}:viewer, {B}:Reviewer ,{C}:owner")
    assert roles == {A: "viewer", B: "reviewer", C: "owner"}
    assert allowed([], roles, A, "viewer") and not allowed([], roles, A, "reviewer")
    assert allowed([], roles, B, "reviewer") and not allowed([], roles, B, "owner")
    assert allowed([], roles, C, "owner")


def test_the_old_admin_list_are_owners_and_the_higher_role_wins() -> None:
    assert role_of([D], {}, D) == "owner"
    assert parse_roles(f"{A}:viewer,{A}:reviewer") == {A: "reviewer"}
    assert allowed([A], {A: "viewer"}, A, "owner")


def test_a_stranger_is_not_an_admin() -> None:
    assert role_of([A], {B: "viewer"}, C) is None
    assert not allowed([], {}, C, "viewer")


@pytest.mark.parametrize("bad", ["nope", f"{A}:god", f"{A}"])
def test_a_malformed_entry_is_an_error_not_an_owner(bad: str) -> None:
    with pytest.raises(ValueError):
        parse_roles(bad)


def test_settings_read_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ADVISORAI_ADMIN_ROLES", f"{A}:viewer,{B}:reviewer")
    s = Settings(_env_file=None)
    assert s.admin_roles == {A: "viewer", B: "reviewer"}
