"""Small DB adapter: SQLite (dev/tests, no server) and Postgres via psycopg (env DATABASE_URL).
SQL is written once with '?' placeholders. On Postgres every transaction runs as role `authenticated` with the
caller's uid in the `request.jwt.claim.sub` setting, so row-level security applies (the app ALSO filters on
user_id; RLS is defence in depth). uid=None means a service transaction (connection's own role): used only for
startup job recovery."""
from __future__ import annotations

import re
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Sequence

MIGRATIONS = Path(__file__).resolve().parents[2] / "supabase" / "migrations"
PORTABLE_SCHEMA = "0001_schema.sql"


class Tx:
    def __init__(self, cur, kind: str) -> None:
        self._cur = cur
        self._kind = kind

    def _sql(self, sql: str) -> str:
        return sql.replace("?", "%s") if self._kind == "pg" else sql

    def run(self, sql: str, params: Sequence[Any] = ()) -> int:
        self._cur.execute(self._sql(sql), tuple(params))
        return self._cur.rowcount

    def all(self, sql: str, params: Sequence[Any] = ()) -> list[dict]:
        self._cur.execute(self._sql(sql), tuple(params))
        cols = [d[0] for d in self._cur.description] if self._cur.description else []
        return [dict(zip(cols, r)) for r in self._cur.fetchall()]

    def one(self, sql: str, params: Sequence[Any] = ()) -> dict | None:
        rows = self.all(sql, params)
        return rows[0] if rows else None


class SqliteDb:
    kind = "sqlite"

    def __init__(self, path: str = ":memory:") -> None:
        self._conn = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._lock = threading.RLock()
        with self._lock:
            self._conn.executescript((MIGRATIONS / PORTABLE_SCHEMA).read_text(encoding="utf-8"))

    @contextmanager
    def tx(self, uid: str | None = None) -> Iterator[Tx]:
        with self._lock:
            cur = self._conn.cursor()
            cur.execute("BEGIN")
            try:
                yield Tx(cur, "sqlite")
                cur.execute("COMMIT")
            except BaseException:
                cur.execute("ROLLBACK")
                raise

    def run(self, sql, params=(), uid=None):
        with self.tx(uid) as t:
            return t.run(sql, params)

    def all(self, sql, params=(), uid=None):
        with self.tx(uid) as t:
            return t.all(sql, params)

    def one(self, sql, params=(), uid=None):
        with self.tx(uid) as t:
            return t.one(sql, params)

    def close(self) -> None:
        self._conn.close()


_UUID = re.compile(r"^[0-9a-fA-F-]{8,64}$")


class PgDb:
    kind = "pg"

    def __init__(self, url: str, role: str = "rohini_backend") -> None:
        import psycopg
        self._psycopg = psycopg
        self.url = url
        self.role = role

    @contextmanager
    def tx(self, uid: str | None = None, *, as_backend: bool = False) -> Iterator[Tx]:
        """uid given: run as the backend role restricted (RLS) to that user. uid None + as_backend: backend role
        with no user (only for SECURITY DEFINER functions such as job recovery). Neither: the connection's role."""
        with self._psycopg.connect(self.url, autocommit=False) as conn:
            with conn.cursor() as cur:
                if uid is not None or as_backend:
                    cur.execute(f"SET LOCAL ROLE {self.role}")
                if uid is not None:
                    if not _UUID.match(uid):
                        raise ValueError("bad uid")
                    cur.execute("SELECT set_config('rohini.uid', %s, true)", (uid,))
                yield Tx(cur, "pg")
            conn.commit()

    def run(self, sql, params=(), uid=None):
        with self.tx(uid) as t:
            return t.run(sql, params)

    def all(self, sql, params=(), uid=None):
        with self.tx(uid) as t:
            return t.all(sql, params)

    def one(self, sql, params=(), uid=None):
        with self.tx(uid) as t:
            return t.one(sql, params)

    def apply_migrations(self, names: Sequence[str] = ("0001_schema.sql", "0002_rls.sql")) -> None:
        with self._psycopg.connect(self.url, autocommit=True) as conn:
            for n in names:
                conn.execute((MIGRATIONS / n).read_text(encoding="utf-8"))

    def close(self) -> None:
        pass


def open_db(url: str | None) -> SqliteDb | PgDb:
    """DATABASE_URL postgres(ql)://... -> PgDb (migrations must be applied); None/'sqlite:...' -> SQLite."""
    if url and url.startswith(("postgres://", "postgresql://")):
        return PgDb(url)
    if url and url.startswith("sqlite:"):
        return SqliteDb(url[len("sqlite:"):] or ":memory:")
    return SqliteDb(":memory:")
