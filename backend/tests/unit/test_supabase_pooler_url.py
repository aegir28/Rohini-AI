"""The cloud migration workflow connects through the IPv4 SESSION POOLER (port 5432) of the fixed project, never the
IPv6-only direct host. These tests run the real resolver script against a local stand-in for the Management API, and
check the workflow text through the repository guard. Nothing here touches Supabase."""

import json
import subprocess
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any, ClassVar

import pytest

from tests.unit import test_repo_guards as g

ROOT = Path(__file__).resolve().parents[3]
SCRIPT = ROOT / "scripts" / "supabase-pooler-url.sh"
REF = "mutwtdtqohmhsrgrkvwd"
PASSWORD = "p@ss/w:rd#1 %"  # characters that must be URL-encoded
TOKEN = "sbp_" + "x" * 40


class Api(BaseHTTPRequestHandler):
    status = 200
    payload: ClassVar[Any] = []
    seen: ClassVar[list[tuple[str, str | None]]] = []

    def do_GET(self) -> None:
        Api.seen.append((self.path, self.headers.get("Authorization")))
        body = json.dumps(Api.payload).encode()
        self.send_response(Api.status)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_: Any) -> None:
        pass


@pytest.fixture
def api() -> Iterator[str]:
    Api.status, Api.payload, Api.seen = 200, [], []
    server = HTTPServer(("127.0.0.1", 0), Api)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def run(url: str, pooler_host: str = "") -> subprocess.CompletedProcess[str]:
    env = {
        "SUPABASE_POOLER_HOST": pooler_host,
        "PATH": "/usr/bin:/bin:/usr/local/bin",
        "SUPABASE_ACCESS_TOKEN": TOKEN,
        "SUPABASE_PROJECT_REF": REF,
        "SUPABASE_DB_PASSWORD": PASSWORD,
        "SUPABASE_API_URL": url,
    }
    return subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, check=False)


def entry(
    host: str = "aws-0-ap-northeast-1.pooler.supabase.com", user: str = f"postgres.{REF}"
) -> dict[str, Any]:
    return {
        "database_type": "PRIMARY",
        "db_host": host,
        "db_user": user,
        "db_port": 6543,
        "pool_mode": "transaction",
    }


def test_it_uses_the_exact_host_from_the_project_configuration_on_port_5432(api: str) -> None:
    Api.payload = [entry("aws-1-ap-northeast-1.pooler.supabase.com")]
    done = run(api)
    assert done.returncode == 0, done.stderr
    url = done.stdout.strip()
    assert url.startswith(f"postgresql://postgres.{REF}:")
    assert url.endswith("@aws-1-ap-northeast-1.pooler.supabase.com:5432/postgres?sslmode=require")
    assert Api.seen == [(f"/v1/projects/{REF}/config/database/pooler", f"Bearer {TOKEN}")]


def test_the_password_is_url_encoded_and_never_in_the_diagnostics(api: str) -> None:
    Api.payload = [entry()]
    done = run(api)
    assert PASSWORD not in done.stdout and "p%40ss%2Fw%3Ard%231%20%25" in done.stdout
    assert (
        PASSWORD not in done.stderr and "p%40ss" not in done.stderr and TOKEN not in done.stderr + done.stdout
    )
    assert "port=5432" in done.stderr


@pytest.mark.parametrize(
    "host",
    [f"db.{REF}.supabase.co", "pooler.supabase.com.evil.example", "localhost", ""],
)
def test_it_refuses_the_direct_host_and_any_non_pooler_host(api: str, host: str) -> None:
    Api.payload = [entry(host)]
    done = run(api)
    assert done.returncode != 0 and done.stdout == ""


def test_it_refuses_another_projects_pooler_user(api: str) -> None:
    Api.payload = [entry(user="postgres.someotherprojectref")]
    assert run(api).returncode != 0


@pytest.mark.parametrize(
    ("status", "message"),
    [(403, "Missing required permission(s): projects_read"), (401, "Invalid access token")],
)
def test_a_permission_error_is_reported_without_falling_back_to_the_direct_host(
    api: str, status: int, message: str
) -> None:
    Api.status, Api.payload = status, {"message": message}
    done = run(api)
    assert done.returncode != 0 and done.stdout == ""
    assert message in done.stderr and f"HTTP {status}" in done.stderr
    assert "supabase.co" not in done.stderr


def test_the_workflow_text_is_as_designed_and_every_database_command_uses_the_pooler_url() -> None:
    text = g.good_cloud()
    assert g.guards.check_cloud_deploy(text) == []
    assert text.count('--db-url "$DB_URL"') == 5 and "bash scripts/supabase-pooler-url.sh" in text
    assert "dry_run" in text and "default: true" in text


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('supabase migration list --db-url "$DB_URL"\n', "supabase migration list\n"),
        ('supabase db push --dry-run --db-url "$DB_URL"\n', "supabase db push --dry-run\n"),
        ('supabase db push --yes --db-url "$DB_URL"', "supabase db push --yes"),
        ('echo "::add-mask::$DB_URL"', "true"),
        (
            'DB_URL="$(bash scripts/supabase-pooler-url.sh)"',
            f'DB_URL="postgresql://postgres@db.{REF}.supabase.co:5432/postgres"',
        ),
        (
            'supabase migration list --db-url "$DB_URL"\n',
            'echo "$DB_URL"\n          supabase migration list --db-url "$DB_URL"\n',
        ),
    ],
)
def test_the_workflow_guard_refuses_a_direct_or_unmasked_connection(old: str, new: str) -> None:
    text = g.good_cloud()
    assert old in text
    # every occurrence is replaced: the guard must catch a missing mask or connection anywhere
    assert "cloud-deploy" in g.cloud_rules(text.replace(old, new))


def test_a_host_given_as_a_repository_variable_is_used_without_calling_the_api(api: str) -> None:
    done = run(api, pooler_host="aws-1-ap-northeast-1.pooler.supabase.com")
    assert done.returncode == 0, done.stderr
    assert done.stdout.strip().endswith(
        "@aws-1-ap-northeast-1.pooler.supabase.com:5432/postgres?sslmode=require"
    )
    assert Api.seen == []  # the configuration lookup (and its token permission) is not needed


@pytest.mark.parametrize("host", [f"db.{REF}.supabase.co", "pooler.supabase.com.evil.example", "10.0.0.1"])
def test_a_variable_host_is_validated_like_any_other(api: str, host: str) -> None:
    done = run(api, pooler_host=host)
    assert done.returncode != 0 and done.stdout == "" and Api.seen == []


def test_the_workflow_reads_the_optional_host_from_a_variable_not_a_secret() -> None:
    text = g.good_cloud()
    assert "SUPABASE_POOLER_HOST: ${{ vars.SUPABASE_POOLER_HOST }}" in text
    assert "secrets.SUPABASE_POOLER_HOST" not in text


def test_the_variable_path_needs_no_access_token(api: str) -> None:
    env = {
        "PATH": "/usr/bin:/bin:/usr/local/bin",
        "SUPABASE_PROJECT_REF": REF,
        "SUPABASE_DB_PASSWORD": PASSWORD,
        "SUPABASE_POOLER_HOST": "aws-0-ap-northeast-1.pooler.supabase.com",
        "SUPABASE_API_URL": api,
    }
    done = subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, check=False)
    assert done.returncode == 0, done.stderr
    # and the API path still insists on a token
    env.pop("SUPABASE_POOLER_HOST")
    assert (
        subprocess.run(["bash", str(SCRIPT)], env=env, capture_output=True, text=True, check=False).returncode
        != 0
    )
