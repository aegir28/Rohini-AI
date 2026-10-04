"""Process management for the live n8n smoke test: a real n8n, a real backend, the stubs, the database."""

import json
import os
import secrets
import signal
import sqlite3
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

import httpx

REPO = Path(__file__).resolve().parents[3]
BACKEND = REPO / "backend"
WORKFLOW_FILES = [
    ("advisorai-05-signed-call.json", "advisorai-signed-call"),
    ("advisorai-10-run-stage.json", "advisorai-run-stage"),
    ("advisorai-20-fanout-stage.json", "advisorai-fanout-stage"),
    ("advisorai-90-error-recovery.json", "advisorai-error-recovery"),
    ("advisorai-00-master.json", "advisorai-master"),
]
# Canary secrets. They exist ONLY in the backend's environment; the test greps every n8n artefact and every log
# for them afterwards. If one shows up there, a boundary was crossed.
CANARY_PROVIDER_KEY = "sk-smoke-canary-" + secrets.token_hex(16)
CANARY_SERVICE_ROLE = "service-role-canary-" + secrets.token_hex(16)
HMAC_SECRET = secrets.token_hex(32)


def wait_http(url: str, *, timeout: float, ok: tuple[int, ...] = (200,)) -> None:
    deadline = time.time() + timeout
    last: object = None
    while time.time() < deadline:
        try:
            if httpx.get(url, timeout=2.0).status_code in ok:
                return
        except httpx.HTTPError as exc:
            last = exc
        time.sleep(0.5)
    raise RuntimeError(f"{url} did not come up in {timeout}s ({last})")


class N8n:
    """A real n8n process with a sanitised environment: no provider key, no database URL, no service-role key."""

    def __init__(self, binary: Path, folder: Path, port: int, api_base: str) -> None:
        self.binary, self.folder, self.port = binary, folder, port
        self.api_base = api_base
        self.log = folder / "n8n.log"
        self.proc: subprocess.Popen[bytes] | None = None
        self.folder.mkdir(parents=True, exist_ok=True)

    def env(self) -> dict[str, str]:
        return {
            "PATH": os.environ["PATH"],
            "HOME": str(self.folder),
            "N8N_USER_FOLDER": str(self.folder),
            "N8N_PORT": str(self.port),
            "N8N_HOST": "127.0.0.1",
            "N8N_LISTEN_ADDRESS": "127.0.0.1",
            "N8N_DIAGNOSTICS_ENABLED": "false",
            "N8N_VERSION_NOTIFICATIONS_ENABLED": "false",
            "N8N_PERSONALIZATION_ENABLED": "false",
            "N8N_HIRING_BANNER_ENABLED": "false",
            "N8N_TEMPLATES_ENABLED": "false",
            "N8N_LOG_LEVEL": "info",
            "N8N_LOG_OUTPUT": "console",
            # What docs/n8n.md requires of the n8n environment, and nothing else:
            "N8N_BLOCK_ENV_ACCESS_IN_NODE": "false",
            "NODE_FUNCTION_ALLOW_BUILTIN": "crypto",
            "ADVISORAI_API_BASE_URL": self.api_base,
            "ADVISORAI_N8N_HMAC_SECRET": HMAC_SECRET,
            "ADVISORAI_N8N_MAX_CLOCK_SKEW_SECONDS": "300",
        }

    def cli(self, *args: str) -> str:
        done = subprocess.run(
            [str(self.binary), *args],
            env=self.env(),
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        return done.stdout + done.stderr

    def import_and_publish(self) -> list[str]:
        out: list[str] = []
        for filename, wf_id in WORKFLOW_FILES:
            out.append(self.cli("import:workflow", f"--input={REPO / 'n8n' / 'workflows' / filename}"))
            out.append(self.cli("publish:workflow", f"--id={wf_id}"))
        return out

    def start(self) -> None:
        log = self.log.open("ab")
        self.proc = subprocess.Popen(
            [str(self.binary), "start"], env=self.env(), stdout=log, stderr=subprocess.STDOUT
        )
        wait_http(f"http://127.0.0.1:{self.port}/healthz", timeout=180)
        # `/healthz` answers before the published workflows' webhooks are registered (seen: a 404 for a few
        # seconds, longer on a cold start). Ready means the master's webhook route exists.
        deadline = time.time() + 120
        url = f"http://127.0.0.1:{self.port}/webhook/advisorai-case-analysis"
        while time.time() < deadline:
            try:
                if httpx.post(url, json={}, timeout=5.0).status_code != 404:
                    return
            except httpx.HTTPError:
                pass
            time.sleep(0.5)
        raise RuntimeError("n8n started but the master webhook was never registered")

    def stop(self, *, kill: bool = False) -> None:
        if self.proc is None:
            return
        self.proc.send_signal(signal.SIGKILL if kill else signal.SIGTERM)
        try:
            self.proc.wait(timeout=30)
        except subprocess.TimeoutExpired:
            self.proc.kill()
        self.proc = None

    def database(self) -> sqlite3.Connection:
        return sqlite3.connect(f"file:{self.folder / '.n8n' / 'database.sqlite'}?mode=ro", uri=True)

    def environ_of_process(self) -> dict[str, str]:
        assert self.proc is not None
        raw = Path(f"/proc/{self.proc.pid}/environ").read_bytes().split(b"\0")
        return dict(item.decode().split("=", 1) for item in raw if b"=" in item)


class Backend:
    def __init__(self, port: int, env: dict[str, str], logfile: Path) -> None:
        self.port, self.env, self.logfile = port, env, logfile
        self.proc: subprocess.Popen[bytes] | None = None

    def start(self) -> None:
        log = self.logfile.open("ab")
        self.proc = subprocess.Popen(
            [sys.executable, "-m", "tests.smoke.backend_launcher"],
            cwd=BACKEND,
            env=self.env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        wait_http(f"http://127.0.0.1:{self.port}/api/v1/health", timeout=60, ok=(200, 404))

    def stop(self) -> None:
        if self.proc is not None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=20)
            except subprocess.TimeoutExpired:
                self.proc.kill()
            self.proc = None


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def new_id() -> uuid.UUID:
    return uuid.uuid4()
