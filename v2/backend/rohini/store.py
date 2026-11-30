"""Checkpoint store interface. SQLite for dev/tests here; Postgres implementation comes in phase 2.
Idempotence key: (case_id, step, input_hash) -> stored record snapshot + trace. Patient data lives only in the
record snapshot, never in traces."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from typing import Any, Protocol


class Store(Protocol):
    def get_step(self, case_id: str, step: str, input_hash: str) -> dict[str, Any] | None: ...
    def put_step(self, case_id: str, run_id: str, step: str, input_hash: str, record_json: str,
                 trace: dict[str, Any], status: str) -> None: ...
    def put_run(self, run_id: str, case_id: str, state: str, info: dict[str, Any]) -> None: ...
    def get_run(self, run_id: str) -> dict[str, Any] | None: ...
    def latest_record(self, run_id: str) -> str | None: ...
    def delete_case(self, case_id: str) -> int: ...


_SCHEMA = """
CREATE TABLE IF NOT EXISTS checkpoints (
  case_id TEXT NOT NULL, step TEXT NOT NULL, input_hash TEXT NOT NULL, run_id TEXT NOT NULL,
  record_json TEXT NOT NULL, trace_json TEXT NOT NULL, status TEXT NOT NULL, seq INTEGER NOT NULL,
  created_at REAL NOT NULL, PRIMARY KEY (case_id, step, input_hash));
CREATE INDEX IF NOT EXISTS ix_ck_run ON checkpoints(run_id, seq);
CREATE TABLE IF NOT EXISTS runs (
  run_id TEXT PRIMARY KEY, case_id TEXT NOT NULL, state TEXT NOT NULL, info_json TEXT NOT NULL, updated_at REAL NOT NULL);
"""


class SQLiteStore:
    def __init__(self, path: str = ":memory:") -> None:
        self._db = sqlite3.connect(path, check_same_thread=False)
        self._lock = threading.Lock()
        with self._lock:
            self._db.executescript(_SCHEMA)
            self._db.commit()
        self._seq = 0

    def get_step(self, case_id, step, input_hash):
        with self._lock:
            row = self._db.execute(
                "SELECT record_json, trace_json, status FROM checkpoints WHERE case_id=? AND step=? AND input_hash=?",
                (case_id, step, input_hash)).fetchone()
        if not row:
            return None
        return {"record_json": row[0], "trace": json.loads(row[1]), "status": row[2]}

    def put_step(self, case_id, run_id, step, input_hash, record_json, trace, status):
        with self._lock:
            self._seq += 1
            self._db.execute(
                "INSERT OR REPLACE INTO checkpoints VALUES (?,?,?,?,?,?,?,?,?)",
                (case_id, step, input_hash, run_id, record_json, json.dumps(trace), status, self._seq, time.time()))
            self._db.commit()

    def put_run(self, run_id, case_id, state, info):
        with self._lock:
            self._db.execute("INSERT OR REPLACE INTO runs VALUES (?,?,?,?,?)",
                             (run_id, case_id, state, json.dumps(info), time.time()))
            self._db.commit()

    def get_run(self, run_id):
        with self._lock:
            row = self._db.execute("SELECT case_id, state, info_json FROM runs WHERE run_id=?", (run_id,)).fetchone()
        return {"case_id": row[0], "state": row[1], "info": json.loads(row[2])} if row else None

    def latest_record(self, run_id):
        with self._lock:
            row = self._db.execute("SELECT record_json FROM checkpoints WHERE run_id=? ORDER BY seq DESC LIMIT 1",
                                   (run_id,)).fetchone()
        return row[0] if row else None

    def delete_case(self, case_id):
        with self._lock:
            n = self._db.execute("DELETE FROM checkpoints WHERE case_id=?", (case_id,)).rowcount
            self._db.execute("DELETE FROM runs WHERE case_id=?", (case_id,))
            self._db.commit()
        return n
