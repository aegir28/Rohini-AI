"""Store interface implemented over the SQL adapter (Postgres in production, SQLite in dev). Bound to one user:
every read filters on user_id and, on Postgres, RLS enforces the same."""
from __future__ import annotations

import json
import time
from typing import Any


class CaseGone(Exception):
    """The case was deleted while a job still held a store handle: nothing may be written any more."""


class SqlStore:
    def __init__(self, db, user_id: str, guard_case: str | None = None) -> None:
        self.db = db
        self.uid = user_id
        self.guard_case = guard_case

    def _alive(self, case_id: str) -> None:
        if self.guard_case is not None and not self.db.one(
                "SELECT 1 AS x FROM cases WHERE id=? AND user_id=?", (case_id, self.uid), uid=self.uid):
            raise CaseGone()

    def get_step(self, case_id: str, step: str, input_hash: str) -> dict[str, Any] | None:
        r = self.db.one("SELECT record_json, trace_json, status FROM checkpoints "
                        "WHERE case_id=? AND step=? AND input_hash=? AND user_id=?",
                        (case_id, step, input_hash, self.uid), uid=self.uid)
        return {"record_json": r["record_json"], "trace": json.loads(r["trace_json"]), "status": r["status"]} if r else None

    def put_step(self, case_id, run_id, step, input_hash, record_json, trace, status) -> None:
        self._alive(case_id)
        with self.db.tx(self.uid) as t:
            seq = (t.one("SELECT COALESCE(MAX(seq),0)+1 AS n FROM checkpoints WHERE case_id=? AND user_id=?",
                         (case_id, self.uid)) or {"n": 1})["n"]
            t.run("INSERT INTO checkpoints (case_id,user_id,step,input_hash,run_id,record_json,trace_json,status,seq,created_at) "
                  "VALUES (?,?,?,?,?,?,?,?,?,?) ON CONFLICT (case_id,step,input_hash) DO UPDATE SET "
                  "run_id=excluded.run_id, record_json=excluded.record_json, trace_json=excluded.trace_json, "
                  "status=excluded.status, seq=excluded.seq, created_at=excluded.created_at",
                  (case_id, self.uid, step, input_hash, run_id, record_json, json.dumps(trace), status, seq, time.time()))

    def put_run(self, run_id, case_id, state, info) -> None:
        self._alive(case_id)
        self.db.run("INSERT INTO runs (run_id,case_id,user_id,state,info_json,updated_at) VALUES (?,?,?,?,?,?) "
                    "ON CONFLICT (run_id) DO UPDATE SET state=excluded.state, info_json=excluded.info_json, "
                    "updated_at=excluded.updated_at WHERE runs.user_id=excluded.user_id",
                    (run_id, case_id, self.uid, state, json.dumps(info), time.time()), uid=self.uid)

    def get_run(self, run_id) -> dict[str, Any] | None:
        r = self.db.one("SELECT case_id, state, info_json FROM runs WHERE run_id=? AND user_id=?",
                        (run_id, self.uid), uid=self.uid)
        return {"case_id": r["case_id"], "state": r["state"], "info": json.loads(r["info_json"])} if r else None

    def latest_record(self, run_id) -> str | None:
        r = self.db.one("SELECT record_json FROM checkpoints WHERE run_id=? AND user_id=? ORDER BY seq DESC LIMIT 1",
                        (run_id, self.uid), uid=self.uid)
        return r["record_json"] if r else None

    def latest_record_for_case(self, case_id: str) -> str | None:
        r = self.db.one("SELECT record_json FROM checkpoints WHERE case_id=? AND user_id=? ORDER BY seq DESC LIMIT 1",
                        (case_id, self.uid), uid=self.uid)
        return r["record_json"] if r else None

    def delete_case(self, case_id: str) -> int:
        with self.db.tx(self.uid) as t:
            n = t.run("DELETE FROM checkpoints WHERE case_id=? AND user_id=?", (case_id, self.uid))
            t.run("DELETE FROM runs WHERE case_id=? AND user_id=?", (case_id, self.uid))
        return n
