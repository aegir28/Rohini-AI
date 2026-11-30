"""SQL access for the API. Every query filters on user_id (and Postgres RLS enforces it again)."""
from __future__ import annotations

import hashlib
import json
import math
import secrets
import time
import uuid
from typing import Any

SHARE_TTL_S = 24 * 3600


def new_id() -> str:
    return uuid.uuid4().hex


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


class Repo:
    def __init__(self, db) -> None:
        self.db = db

    # ---- cases
    def create_case(self, uid: str, language: str) -> dict:
        cid, now = new_id(), time.time()
        self.db.run("INSERT INTO cases (id,user_id,language,data_class,state,record_version,created_at,updated_at) "
                    "VALUES (?,?,?,'synthetic','created',1,?,?)", (cid, uid, language, now, now), uid=uid)
        return self.get_case(uid, cid)  # type: ignore[return-value]

    def get_case(self, uid: str, cid: str) -> dict | None:
        return self.db.one("SELECT * FROM cases WHERE id=? AND user_id=?", (cid, uid), uid=uid)

    def list_cases(self, uid: str) -> list[dict]:
        return self.db.all("SELECT * FROM cases WHERE user_id=? ORDER BY created_at, id", (uid,), uid=uid)

    def update_case(self, uid: str, cid: str, **f: Any) -> None:
        f["updated_at"] = time.time()
        cols = ", ".join(f"{k}=?" for k in f)
        self.db.run(f"UPDATE cases SET {cols} WHERE id=? AND user_id=?", (*f.values(), cid, uid), uid=uid)

    def cas_state(self, uid: str, cid: str, expect: tuple[str, ...], new: str, run_id: str | None = None) -> bool:
        """Atomic compare-and-set of the case state (guards concurrent analyze/answers)."""
        marks = ",".join("?" for _ in expect)
        sql = f"UPDATE cases SET state=?, updated_at=?" + (", active_run_id=?" if run_id else "") + \
              f" WHERE id=? AND user_id=? AND state IN ({marks})"
        params: list[Any] = [new, time.time()] + ([run_id] if run_id else []) + [cid, uid, *expect]
        return self.db.run(sql, params, uid=uid) == 1

    # ---- documents
    def add_doc(self, uid: str, cid: str, name: str, mime: str, sha: str, pages: int, path: str) -> dict:
        did = new_id()
        self.db.run("INSERT INTO documents (id,case_id,user_id,name,mime,sha256,pages,status,storage_path,created_at) "
                    "VALUES (?,?,?,?,?,?,?,'queued',?,?)", (did, cid, uid, name, mime, sha, pages, path, time.time()),
                    uid=uid)
        return self.get_doc(uid, cid, did)  # type: ignore[return-value]

    def get_doc(self, uid: str, cid: str, did: str) -> dict | None:
        return self.db.one("SELECT * FROM documents WHERE id=? AND case_id=? AND user_id=?", (did, cid, uid), uid=uid)

    def list_docs(self, uid: str, cid: str) -> list[dict]:
        return self.db.all("SELECT * FROM documents WHERE case_id=? AND user_id=? ORDER BY created_at, id",
                           (cid, uid), uid=uid)

    def update_doc(self, uid: str, did: str, **f: Any) -> None:
        cols = ", ".join(f"{k}=?" for k in f)
        self.db.run(f"UPDATE documents SET {cols} WHERE id=? AND user_id=?", (*f.values(), did, uid), uid=uid)

    # ---- jobs
    def create_job(self, uid: str, cid: str, kind: str, payload: dict) -> str:
        jid, now = new_id(), time.time()
        self.db.run("INSERT INTO jobs (job_id,case_id,user_id,kind,payload,state,attempts,created_at,updated_at) "
                    "VALUES (?,?,?,?,?,'queued',0,?,?)", (jid, cid, uid, kind, json.dumps(payload), now, now), uid=uid)
        return jid

    def get_job(self, uid: str, jid: str) -> dict | None:
        return self.db.one("SELECT * FROM jobs WHERE job_id=? AND user_id=?", (jid, uid), uid=uid)

    def latest_job(self, uid: str, cid: str) -> dict | None:
        return self.db.one("SELECT * FROM jobs WHERE case_id=? AND user_id=? ORDER BY created_at DESC, job_id DESC LIMIT 1",
                           (cid, uid), uid=uid)

    def update_job(self, uid: str, jid: str, **f: Any) -> None:
        f["updated_at"] = time.time()
        cols = ", ".join(f"{k}=?" for k in f)
        self.db.run(f"UPDATE jobs SET {cols} WHERE job_id=? AND user_id=?", (*f.values(), jid, uid), uid=uid)

    def unfinished_jobs(self) -> list[dict]:
        """Service transaction (no user): used only at startup to resume or mark incomplete."""
        if self.db.kind == "pg":
            with self.db.tx(None, as_backend=True) as t:      # SECURITY DEFINER function: no RLS-bypass role needed
                return t.all("SELECT * FROM public.list_unfinished_jobs()")
        return self.db.all("SELECT * FROM jobs WHERE state IN ('queued','running') ORDER BY created_at")

    # ---- budgets and rate limits
    def budget_ok(self, uid: str, cid: str, case_cap: float, user_cap: float) -> bool:
        c = self.db.one("SELECT spent_usd FROM case_budget WHERE case_id=? AND user_id=?", (cid, uid), uid=uid)
        u = self.db.one("SELECT spent_usd FROM user_budget WHERE user_id=?", (uid,), uid=uid)
        return (c["spent_usd"] if c else 0.0) < case_cap and (u["spent_usd"] if u else 0.0) < user_cap

    def reserve(self, uid: str, cid: str, run_cap: float, case_cap: float, user_cap: float) -> float | None:
        """Atomically reserve min(run cap, case remaining, user remaining) on BOTH ledgers. None = nothing left."""
        with self.db.tx(uid) as t:
            if self.db.kind == "pg":
                t.run("SELECT pg_advisory_xact_lock(hashtext(?))", (uid,))
            c = t.one("SELECT spent_usd FROM case_budget WHERE case_id=? AND user_id=?", (cid, uid))
            u = t.one("SELECT spent_usd FROM user_budget WHERE user_id=?", (uid,))
            amt = min(run_cap, case_cap - (c["spent_usd"] if c else 0.0), user_cap - (u["spent_usd"] if u else 0.0))
            if amt <= 1e-9:
                return None
            t.run("INSERT INTO case_budget (case_id,user_id,spent_usd,cap_usd) VALUES (?,?,?,?) "
                  "ON CONFLICT (case_id) DO UPDATE SET spent_usd = case_budget.spent_usd + excluded.spent_usd",
                  (cid, uid, amt, case_cap))
            t.run("INSERT INTO user_budget (user_id,spent_usd,cap_usd) VALUES (?,?,?) "
                  "ON CONFLICT (user_id) DO UPDATE SET spent_usd = user_budget.spent_usd + excluded.spent_usd",
                  (uid, amt, user_cap))
            return amt

    def settle(self, uid: str, cid: str, reserved: float, actual: float) -> None:
        """Replace a reservation by the real cost (overruns are booked, never hidden). Safe if the case is gone."""
        delta = actual - reserved
        if abs(delta) < 1e-12:
            return
        with self.db.tx(uid) as t:
            t.run("UPDATE case_budget SET spent_usd = MAX(spent_usd + ?, 0) WHERE case_id=? AND user_id=?"
                  if self.db.kind == "sqlite" else
                  "UPDATE case_budget SET spent_usd = GREATEST(spent_usd + ?, 0) WHERE case_id=? AND user_id=?",
                  (delta, cid, uid))
            t.run("UPDATE user_budget SET spent_usd = MAX(spent_usd + ?, 0) WHERE user_id=?"
                  if self.db.kind == "sqlite" else
                  "UPDATE user_budget SET spent_usd = GREATEST(spent_usd + ?, 0) WHERE user_id=?", (delta, uid))

    def set_urgent(self, uid: str, cid: str, rule_id: str) -> None:
        """Alarms only ever get SET (first one wins); they are cleared only by a new record version."""
        self.db.run("UPDATE cases SET urgent_rule_id=?, updated_at=? WHERE id=? AND user_id=? AND urgent_rule_id IS NULL",
                    (rule_id, time.time(), cid, uid), uid=uid)

    def add_spend(self, uid: str, cid: str, usd: float, case_cap: float, user_cap: float) -> None:
        if usd <= 0:
            return
        with self.db.tx(uid) as t:
            t.run("INSERT INTO case_budget (case_id,user_id,spent_usd,cap_usd) VALUES (?,?,?,?) "
                  "ON CONFLICT (case_id) DO UPDATE SET spent_usd = case_budget.spent_usd + excluded.spent_usd",
                  (cid, uid, usd, case_cap))
            t.run("INSERT INTO user_budget (user_id,spent_usd,cap_usd) VALUES (?,?,?) "
                  "ON CONFLICT (user_id) DO UPDATE SET spent_usd = user_budget.spent_usd + excluded.spent_usd",
                  (uid, usd, user_cap))

    def rate_hit(self, uid: str, bucket: str, limit: int, window_s: float, now: float | None = None) -> int | None:
        """Sliding window. Returns None if allowed, else retry_after seconds."""
        now = time.time() if now is None else now
        with self.db.tx(uid) as t:
            if self.db.kind == "pg":                          # serialise per user+bucket: no read-then-insert race
                t.run("SELECT pg_advisory_xact_lock(hashtext(?))", (uid + ":" + bucket,))
            t.run("DELETE FROM rate_events WHERE user_id=? AND bucket=? AND ts<?", (uid, bucket, now - window_s))
            rows = t.all("SELECT ts FROM rate_events WHERE user_id=? AND bucket=? ORDER BY ts", (uid, bucket))
            if len(rows) >= limit:
                return max(1, math.ceil(rows[0]["ts"] + window_s - now))
            t.run("INSERT INTO rate_events (user_id,bucket,ts) VALUES (?,?,?)", (uid, bucket, now))
        return None

    # ---- record items / traces
    def save_record_items(self, uid: str, cid: str, record_version: int, items: list[tuple[str, str, int, str]]) -> None:
        with self.db.tx(uid) as t:
            t.run("DELETE FROM record_items WHERE case_id=? AND user_id=? AND record_version=?",
                  (cid, uid, record_version))
            for sec, iid, ver, body in items:
                t.run("INSERT INTO record_items (case_id,user_id,record_version,section,item_id,item_version,body) "
                      "VALUES (?,?,?,?,?,?,?)", (cid, uid, record_version, sec, iid, ver, body))

    def save_traces(self, uid: str, cid: str, run_id: str, traces: list[dict]) -> None:
        with self.db.tx(uid) as t:
            t.run("DELETE FROM traces WHERE case_id=? AND user_id=? AND run_id=?", (cid, uid, run_id))
            for i, tr in enumerate(traces):
                t.run("INSERT INTO traces (id,case_id,user_id,run_id,step,body) VALUES (?,?,?,?,?,?)",
                      (f"{cid}:{run_id}:{i}", cid, uid, run_id, tr.get("step", ""), json.dumps(tr)))

    # ---- shares
    def create_share(self, uid: str, cid: str, result_json: str, ttl_s: float = SHARE_TTL_S,
                     now: float | None = None) -> tuple[str, float]:
        now = time.time() if now is None else now
        token = secrets.token_urlsafe(32)               # 256 bits
        exp = now + ttl_s
        self.db.run("INSERT INTO share_links (token_hash,case_id,user_id,result_json,created_at,expires_at,revoked) "
                    "VALUES (?,?,?,?,?,?,0)", (token_hash(token), cid, uid, result_json, now, exp), uid=uid)
        return token, exp

    def revoke_share(self, uid: str, cid: str, token: str) -> bool:
        return self.db.run("UPDATE share_links SET revoked=1 WHERE token_hash=? AND case_id=? AND user_id=?",
                           (token_hash(token), cid, uid), uid=uid) == 1

    def revoke_case_shares(self, uid: str, cid: str) -> None:
        self.db.run("UPDATE share_links SET revoked=1 WHERE case_id=? AND user_id=?", (cid, uid), uid=uid)

    def share_lookup(self, token: str, now: float | None = None) -> str | None:
        """Public: no user. On Postgres this goes through the SECURITY DEFINER function share_lookup()."""
        h = token_hash(token)
        if self.db.kind == "pg":
            with self.db.tx(None) as t:
                t.run("SET LOCAL ROLE anon")
                r = t.one("SELECT public.share_lookup(?) AS r", (h,))
            return r["r"] if r else None
        now = time.time() if now is None else now
        r = self.db.one("SELECT result_json FROM share_links WHERE token_hash=? AND revoked=0 AND expires_at>?", (h, now))
        return r["result_json"] if r else None

    # ---- deletion
    def delete_case_rows(self, uid: str, cid: str) -> None:
        with self.db.tx(uid) as t:
            for table in ("share_links", "traces", "record_items", "checkpoints", "runs", "jobs", "documents",
                          "case_budget"):
                t.run(f"DELETE FROM {table} WHERE case_id=? AND user_id=?", (cid, uid))
            t.run("DELETE FROM cases WHERE id=? AND user_id=?", (cid, uid))

    def reset_case_derived(self, uid: str, cid: str) -> None:
        """New record version (e.g. after a document delete): derived data and shares go; documents stay."""
        with self.db.tx(uid) as t:
            for table in ("share_links", "traces", "record_items", "checkpoints", "runs", "jobs"):
                t.run(f"DELETE FROM {table} WHERE case_id=? AND user_id=?", (cid, uid))
