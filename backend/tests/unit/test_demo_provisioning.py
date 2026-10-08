"""The owner-run demo-user script: five ordinary users, no password anywhere but the 0600 file, idempotent."""

import importlib.util
import json
import stat
from pathlib import Path
from typing import Any

import httpx
import pytest

SCRIPT = Path(__file__).parents[3] / "scripts" / "provision_demo_users.py"
spec = importlib.util.spec_from_file_location("provision_demo_users", SCRIPT)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def client(
    existing: frozenset[str] = frozenset(), seen: list[tuple[httpx.Request, dict[str, Any]]] | None = None
) -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        if seen is not None:
            seen.append((request, body))
        if body["email"] in existing:
            return httpx.Response(422, text="A user with this email address has already been registered")
        return httpx.Response(200, json={"id": "x"})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_five_ordinary_confirmed_users_with_distinct_strong_passwords() -> None:
    seen: list[tuple[httpx.Request, dict[str, Any]]] = []
    rows = mod.provision(client(seen=seen), "https://x.supabase.co", "k", "demo.example.org")
    assert [r[0] for r in rows] == [f"AdvisorAI Demo User {n:02d}" for n in range(1, 6)]
    passwords = [r[2] for r in rows]
    assert len(set(passwords)) == 5 and all(p and len(p) >= 30 for p in passwords)
    for request, body in seen:
        assert request.url.path == "/auth/v1/admin/users"
        assert body["email_confirm"] is True
        assert set(body) == {
            "email",
            "password",
            "email_confirm",
            "user_metadata",
        }  # no role, no app_metadata
        assert "admin" not in json.dumps(body["user_metadata"]).lower()


def test_existing_users_are_left_untouched() -> None:
    rows = mod.provision(client(frozenset({"advisorai.demo02@d.org"})), "https://x.supabase.co", "k", "d.org")
    assert rows[1][2] is None and all(r[2] for i, r in enumerate(rows) if i != 1)


def test_an_unexpected_answer_stops_without_leaking_provider_text() -> None:
    bad = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500, text="secret-detail")))
    with pytest.raises(SystemExit) as exc:
        mod.provision(bad, "https://x.supabase.co", "k", "d.org")
    assert "secret-detail" not in str(exc.value)


def test_credentials_file_is_0600_and_refused_inside_the_repository(tmp_path: Path) -> None:
    out = tmp_path / "creds.txt"
    mod.write_credentials(out, [("A", "a@d.org", "pw-1")])
    assert stat.S_IMODE(out.stat().st_mode) == 0o600
    with pytest.raises(SystemExit):
        mod.write_credentials(SCRIPT.parent / "creds.txt", [("A", "a@d.org", "pw-1")])
