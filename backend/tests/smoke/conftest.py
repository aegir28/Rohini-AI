"""Live n8n smoke test fixtures. Skipped unless a real n8n binary and the local database are provided:

    ADVISORAI_TEST_N8N_BIN              path to the n8n executable (e.g. .../node_modules/.bin/n8n)
    ADVISORAI_TEST_ADMIN_DATABASE_URL   postgresql+asyncpg://postgres@127.0.0.1:54322/advisorai  (supabase/native/run.sh up)

Nothing is mocked between FastAPI, n8n, the backend capability API, the AI Gateway (fake provider), the ledger and
Postgres. Only Supabase Auth's JWKS endpoint and Storage API are stubs (stubs.py)."""

import asyncio
import os
import secrets
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine

from tests.docs_support import make_pdf
from tests.orch_support import PAGE
from tests.smoke.stack import (
    CANARY_PROVIDER_KEY,
    CANARY_SERVICE_ROLE,
    HMAC_SECRET,
    Backend,
    N8n,
    wait_http,
)
from tests.smoke.stubs import ServerThread, jwks_app, new_keypair, storage_app
from tests.support import ISSUER, claims, mint

ENV_N8N = "ADVISORAI_TEST_N8N_BIN"
ENV_ADMIN = "ADVISORAI_TEST_ADMIN_DATABASE_URL"
PORT_BACKEND, PORT_N8N, PORT_JWKS, PORT_STORAGE, PORT_WIRE = 18000, 15678, 18101, 18102, 18215
# `fake` (default): the offline FakeProvider. `wire`: the REAL adapter against a LOCAL wire-compatible server.
# Neither is a real provider. Select with ADVISORAI_TEST_SMOKE_PROVIDER=wire.
SMOKE_PROVIDER = os.environ.get("ADVISORAI_TEST_SMOKE_PROVIDER", "fake")


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    if os.environ.get(ENV_N8N) and os.environ.get(ENV_ADMIN):
        return
    skip = pytest.mark.skip(reason=f"live n8n smoke test: set {ENV_N8N} and {ENV_ADMIN} (see conftest.py)")
    for item in items:
        if "smoke" in item.keywords or "tests/smoke" in str(item.fspath):
            item.add_marker(skip)


def run_sql(sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    async def go() -> list[dict[str, Any]]:
        engine = create_async_engine(os.environ[ENV_ADMIN])
        try:
            async with engine.begin() as conn:
                result = await conn.execute(text(sql), params or {})
                return [dict(r._mapping) for r in result] if result.returns_rows else []
        finally:
            await engine.dispose()

    return asyncio.run(go())


@dataclass
class Case:
    user_id: uuid.UUID
    case_id: uuid.UUID
    document_id: uuid.UUID
    token: str


@dataclass
class Stack:
    n8n: N8n
    backend: Backend
    base: str
    workdir: Path
    control: Path
    request_log: Path
    keys: Any
    objects: dict[str, bytes]
    import_output: list[str] = field(default_factory=list)
    db_passwords: dict[str, str] = field(default_factory=dict)

    def headers(self, case: Case, **extra: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {case.token}", **extra}

    def new_case(self, *, concern: str = "I want a second opinion on my diabetes treatment.") -> Case:
        user_id, case_id, patient_id, doc_id = (uuid.uuid4() for _ in range(4))
        run_sql(
            "insert into auth.users (id, aud, role, email, raw_user_meta_data) values"
            " (:id, 'authenticated', 'authenticated', :email, cast(:meta as jsonb))",
            {
                "id": user_id,
                "email": f"{user_id.hex[:12]}@advisorai.test",
                "meta": '{"full_name": "Smoke Test"}',
            },
        )
        run_sql(
            "insert into public.patients (id, owner_user_id, age_years, sex) values (:p, :o, 52, 'F')",
            {"p": patient_id, "o": user_id},
        )
        run_sql(
            "insert into public.cases (id, owner_user_id, patient_id, code, concern)"
            " values (:c, :o, :p, :code, :concern)",
            {
                "c": case_id,
                "o": user_id,
                "p": patient_id,
                "code": f"AC-{case_id.hex[:6].upper()}",
                "concern": concern,
            },
        )
        path = f"{user_id}/{case_id}/{doc_id}"
        run_sql(
            "insert into public.documents (id, owner_user_id, case_id, type, title, status, storage_path,"
            " mime_type, size_bytes, pages) values (:d, :o, :c, 'lab', 'synthetic.pdf', 'ready', :path,"
            " 'application/pdf', 1000, 1)",
            {"d": doc_id, "o": user_id, "c": case_id, "path": path},
        )
        self.objects[path] = make_pdf([PAGE])
        token = mint(self.keys, claims(sub=user_id))
        return Case(user_id, case_id, doc_id, token)

    def set_control(self, **control: Any) -> None:
        import json

        self.control.write_text(json.dumps({**control, "nonce": uuid.uuid4().hex}))

    def start_analysis(self, case: Case, key: str | None = None) -> httpx.Response:
        return httpx.post(
            f"{self.base}/api/v1/cases/{case.case_id}/analysis",
            headers=self.headers(case, **{"Idempotency-Key": key or f"smoke-{uuid.uuid4().hex}"}),
            timeout=30,
        )

    def run(self, run_id: str) -> dict[str, Any]:
        rows = run_sql(
            "select id, status, definition, orchestrator, external_execution_id from public.workflow_runs where id = :r",
            {"r": uuid.UUID(run_id)},
        )
        return rows[0]

    def steps(self, run_id: str) -> dict[str, dict[str, Any]]:
        rows = run_sql(
            "select node, status, error_code as reason_code, note from public.workflow_steps where run_id = :r order by n",
            {"r": uuid.UUID(run_id)},
        )
        return {r["node"]: r for r in rows}

    def artifacts(self, run_id: str) -> dict[str, dict[str, Any]]:
        rows = run_sql(
            "select kind, key, status, reason_code, payload from public.analysis_artifacts where run_id = :r",
            {"r": uuid.UUID(run_id)},
        )
        return {f"{r['kind']}:{r['key']}": r for r in rows}

    def usage(self, run_id: str) -> list[dict[str, Any]]:
        return run_sql(
            "select node, provider, model, outcome, cost_micro_usd from public.model_usage where run_id = :r"
            " order by created_at",
            {"r": uuid.UUID(run_id)},
        )

    def requests_for(self, run_id: str) -> list[dict[str, Any]]:
        from tests.smoke.stack import read_jsonl

        return [r for r in read_jsonl(self.request_log) if run_id in r["path"]]

    def signed_internal(
        self,
        method: str,
        path: str,
        body: bytes = b"{}",
        *,
        secret: str | None = None,
        ts_offset: int = 0,
        tamper: bool = False,
    ) -> httpx.Response:
        import time

        from app.orchestration.signing import SIGNATURE_HEADER, TIMESTAMP_HEADER, sign

        ts, signature = sign(
            (secret or HMAC_SECRET).encode(), method, path, body, int(time.time()) + ts_offset
        )
        return httpx.request(
            method,
            f"{self.base}{path}",
            content=(body + b" ") if tamper else body,
            headers={"Content-Type": "application/json", TIMESTAMP_HEADER: ts, SIGNATURE_HEADER: signature},
            timeout=60,
        )

    def restart_n8n(self, *, kill: bool = False) -> None:
        self.n8n.stop(kill=kill)
        self.n8n.start()

    def wait_for_end(self, run_id: str, timeout: float = 240) -> dict[str, Any]:
        import time

        deadline = time.time() + timeout
        while time.time() < deadline:
            run = self.run(run_id)
            if run["status"] not in ("queued", "running"):
                return run
            time.sleep(1.0)
        raise AssertionError(f"run {run_id} did not finish in {timeout}s: {self.run(run_id)}")


@pytest.fixture(scope="session")
def stack(tmp_path_factory: pytest.TempPathFactory) -> Iterator[Stack]:
    workdir = tmp_path_factory.mktemp("smoke")
    keys = new_keypair()
    objects: dict[str, bytes] = {}
    jwks = ServerThread(jwks_app(keys), PORT_JWKS)
    storage = ServerThread(storage_app(objects), PORT_STORAGE)
    jwks.start()
    storage.start()
    wire = None
    if SMOKE_PROVIDER == "wire":
        from tests.ai_support import verified_registry_raw, write_registry
        from tests.smoke import wire_responder
        from tests.wire_provider import WireServer

        wire = WireServer(port=PORT_WIRE, expected_key=CANARY_PROVIDER_KEY)
        wire.responder = wire_responder.make(workdir / "control.json")
        wire.start()
        (workdir / "wire-registry").mkdir()
        write_registry(workdir / "wire-registry", verified_registry_raw())

    # The two application logins get throw-away passwords, exactly as the integration tests do.
    urls: dict[str, str] = {}
    passwords: dict[str, str] = {}
    for role in ("app_backend", "app_system"):
        password = secrets.token_hex(16)
        passwords[role] = password
        run_sql(f"alter role {role} with password '{password}'")
        urls[role] = (
            make_url(os.environ[ENV_ADMIN])
            .set(username=role, password=password)
            .render_as_string(hide_password=False)
        )
    base = f"http://127.0.0.1:{PORT_BACKEND}"
    control, request_log = workdir / "control.json", workdir / "requests.jsonl"
    control.write_text("{}")
    # The timeout test needs one stage with a short timeout and one retry: an override COPY of the workflow
    # definitions (the repository file is untouched). Every other stage keeps its normal values.
    original = (Path(__file__).resolve().parents[3] / "registry" / "workflows.yaml").read_text()
    needle = "- {id: fact_extraction, kind: single, handler: fact_extraction, critical: true,"
    assert original.count(needle) == 2
    overridden = original.replace(needle, needle + " retries: 1, backoff_seconds: 1, timeout_seconds: 10,")
    workflows_file = workdir / "workflows.smoke.yaml"
    workflows_file.write_text(overridden)
    backend_env = {
        "PATH": os.environ["PATH"],
        "PYTHONPATH": str(Path(__file__).resolve().parents[2]),
        "SMOKE_CONTROL_FILE": str(control),
        "SMOKE_REQUEST_LOG": str(request_log),
        "SMOKE_BACKEND_PORT": str(PORT_BACKEND),
        "SMOKE_WORKFLOWS_FILE": str(workflows_file),
        "ADVISORAI_ENVIRONMENT": "local",
        "ADVISORAI_DOCS_ENABLED": "false",
        "ADVISORAI_DATABASE_URL": urls["app_backend"],
        "ADVISORAI_SYSTEM_DATABASE_URL": urls["app_system"],
        "ADVISORAI_SUPABASE_JWKS_URL": f"http://127.0.0.1:{PORT_JWKS}/jwks.json",
        "ADVISORAI_SUPABASE_JWT_ISSUER": ISSUER,
        "ADVISORAI_SUPABASE_URL": f"http://127.0.0.1:{PORT_STORAGE}",
        "ADVISORAI_SUPABASE_SERVICE_ROLE_KEY": CANARY_SERVICE_ROLE,
        "ADVISORAI_AUDIT_IP_HMAC_SECRET": secrets.token_hex(32),
        "ADVISORAI_N8N_ENABLED": "true",
        "ADVISORAI_N8N_WEBHOOK_URL": f"http://127.0.0.1:{PORT_N8N}/webhook/advisorai-case-analysis",
        "ADVISORAI_N8N_HMAC_SECRET": HMAC_SECRET,
        "ADVISORAI_AI_PROVIDER": "openai" if SMOKE_PROVIDER == "wire" else "fake",
        "SMOKE_PROVIDER": SMOKE_PROVIDER,
        "SMOKE_WIRE_REGISTRY": str(workdir / "wire-registry" / "models.yaml"),
        "ADVISORAI_OPENAI_BASE_URL": f"http://127.0.0.1:{PORT_WIRE}/v1",
        **(
            {"ADVISORAI_AI_MODELS_FILE": str(workdir / "wire-registry" / "models.yaml")}
            if SMOKE_PROVIDER == "wire"
            else {}
        ),
        # A provider key that exists ONLY here. The fake provider never reads it; the test proves n8n never sees it.
        "ADVISORAI_OPENAI_API_KEY": CANARY_PROVIDER_KEY,
        "ADVISORAI_CORS_ORIGINS": "http://localhost:3000",
    }
    n8n = N8n(Path(os.environ[ENV_N8N]), workdir / "n8n", PORT_N8N, base)
    backend = Backend(PORT_BACKEND, backend_env, workdir / "backend.log")
    s = Stack(n8n, backend, base, workdir, control, request_log, keys, objects, db_passwords=passwords)
    try:
        s.import_output = n8n.import_and_publish()
        n8n.start()
        backend.start()
        wait_http(f"{base}/api/v1/health", timeout=30)
        yield s
    finally:
        backend.stop()
        n8n.stop()
        jwks.stop()
        storage.stop()
        if wire is not None:
            wire.stop()
