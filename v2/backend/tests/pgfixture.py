"""Starts a throwaway local Postgres 16 for tests (runs initdb/pg_ctl as OS user postgres). If that is not possible
the dependent tests are skipped with a clear 'NOT TESTED' message. Nothing online."""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import tempfile
from pathlib import Path

import pytest

PGBIN = Path(os.environ.get("ROHINI_PGBIN", "/usr/lib/postgresql/16/bin"))
SHIM = Path(__file__).parent / "pg_shim.sql"
NOT_TESTED = "NOT TESTED: local Postgres 16 could not be started (needs /usr/lib/postgresql/16/bin and root->postgres su)"


def _free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


def _su(cmd: str) -> subprocess.CompletedProcess:
    return subprocess.run(["su", "postgres", "-c", cmd], capture_output=True, text=True, timeout=120)


@pytest.fixture(scope="session")
def pg_url():
    if not (PGBIN / "initdb").exists() or shutil.which("su") is None or os.geteuid() != 0:
        pytest.skip(NOT_TESTED)
    base = Path(tempfile.mkdtemp(prefix="rohini_pg_"))
    os.chmod(base, 0o755)
    data, sock = base / "data", base / "sock"
    sock.mkdir()
    shutil.chown(base, "postgres")
    shutil.chown(sock, "postgres")
    port = _free_port()
    try:
        r = _su(f"{PGBIN}/initdb -D {data} -A trust")
        if r.returncode:
            pytest.skip(NOT_TESTED + " (initdb failed)")
        r = _su(f"{PGBIN}/pg_ctl -D {data} -o '-p {port} -k {sock} -c listen_addresses=127.0.0.1' -w -l {base}/log start")
        if r.returncode:
            pytest.skip(NOT_TESTED + " (pg_ctl start failed)")
    except Exception:
        pytest.skip(NOT_TESTED)
    import psycopg
    admin = f"postgresql://postgres@127.0.0.1:{port}/postgres"
    with psycopg.connect(admin, autocommit=True) as c:
        c.execute("CREATE DATABASE rohini_test")
    url = f"postgresql://postgres@127.0.0.1:{port}/rohini_test"
    with psycopg.connect(url, autocommit=True) as c:
        c.execute(SHIM.read_text())
    from rohini.db import PgDb
    PgDb(url).apply_migrations()
    with psycopg.connect(url, autocommit=True) as c:      # a NON-superuser, NOBYPASSRLS login like production
        c.execute("CREATE ROLE rohini_app LOGIN NOSUPERUSER NOBYPASSRLS IN ROLE rohini_backend, anon")
    yield url
    _su(f"{PGBIN}/pg_ctl -D {data} -m immediate stop")
    shutil.rmtree(base, ignore_errors=True)


@pytest.fixture(scope="session")
def pg_app_url(pg_url):
    """Connection as the non-superuser login role (cannot bypass RLS)."""
    return pg_url.replace("postgres@", "rohini_app@")
