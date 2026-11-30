"""Postgres 16 tests: migrations, row-level security with two users, API end-to-end on Postgres.
Skipped with 'NOT TESTED: ...' if the local Postgres cannot be started (see tests/pgfixture.py)."""
import json
import time

import pytest
from fastapi.testclient import TestClient

from rohini.api.repo import Repo, token_hash
from rohini.db import PgDb
from rohini.sqlstore import SqlStore
from tests.apihelpers import USER_A, USER_B, auth, make_client, new_case, pdf, run_full, upload, wait_state

TABLES = ["cases", "documents", "record_items", "runs", "checkpoints", "jobs", "traces", "share_links",
          "case_budget", "user_budget", "rate_events"]


@pytest.fixture()
def pg(pg_url):
    return PgDb(pg_url)


def seed(pg, uid):
    repo = Repo(pg)
    c = repo.create_case(uid, "en")
    cid = c["id"]
    repo.add_doc(uid, cid, "a.pdf", "application/pdf", "sha" + cid, 1, f"{uid}/{cid}/x")
    repo.create_job(uid, cid, "analyze", {})
    repo.save_record_items(uid, cid, 1, [("facts", "f1", 1, "{}")])
    rid = "r" + cid
    repo.save_traces(uid, cid, rid, [{"step": "reading"}])
    repo.add_spend(uid, cid, 0.1, 1.0, 5.0)
    repo.rate_hit(uid, "read", 10, 60)
    store = SqlStore(pg, uid)
    store.put_step(cid, rid, "reading", "h1", "{}", {"step": "reading"}, "done")
    store.put_run(rid, cid, "running", {})
    token, _ = repo.create_share(uid, cid, json.dumps({"ok": 1}))
    return cid, token


def as_role(pg_url, role, uid=None):
    import psycopg
    conn = psycopg.connect(pg_url, autocommit=False)
    cur = conn.cursor()
    cur.execute(f"SET LOCAL ROLE {role}")
    if uid:
        cur.execute("SELECT set_config('request.jwt.claim.sub', %s, true)", (uid,))
        cur.execute("SELECT set_config('rohini.uid', %s, true)", (uid,))
    return conn, cur


def test_migrations_applied_with_rls_on_every_table(pg, pg_url):
    rows = pg.all("SELECT relname, relrowsecurity, relforcerowsecurity FROM pg_class c JOIN pg_namespace n "
                  "ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind='r'")
    by = {r["relname"]: r for r in rows}
    assert set(TABLES) <= set(by)
    for t in TABLES:
        assert by[t]["relrowsecurity"] and by[t]["relforcerowsecurity"], t
    pol = {r["tablename"] for r in pg.all("SELECT tablename FROM pg_policies WHERE schemaname='public'")}
    assert set(TABLES) <= pol


def test_two_users_cannot_read_write_or_delete_each_others_rows(pg, pg_url):
    import psycopg
    a_case, a_tok = seed(pg, USER_A)
    b_case, _ = seed(pg, USER_B)
    for t in TABLES:
        # as the end-user role: B sees only B's rows
        conn, cur = as_role(pg_url, "authenticated", USER_B)
        cur.execute(f"SELECT user_id FROM {t}")
        assert {r[0] for r in cur.fetchall()} == {USER_B}, t
        conn.rollback(); conn.close()
        # as the backend role acting for B: cannot read, change or delete A's rows
        conn, cur = as_role(pg_url, "rohini_backend", USER_B)
        cur.execute(f"SELECT user_id FROM {t}")
        assert {r[0] for r in cur.fetchall()} == {USER_B}, t
        cur.execute(f"UPDATE {t} SET user_id = user_id WHERE user_id = %s", (USER_A,))
        assert cur.rowcount == 0, t
        cur.execute(f"DELETE FROM {t} WHERE user_id = %s", (USER_A,))
        assert cur.rowcount == 0, t
        conn.rollback(); conn.close()
    conn, cur = as_role(pg_url, "rohini_backend", USER_B)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):          # cannot hand rows to A
        cur.execute("INSERT INTO cases (id,user_id,language,created_at,updated_at) VALUES ('evil',%s,'en',1,1)", (USER_A,))
    conn.rollback(); conn.close()
    conn, cur = as_role(pg_url, "rohini_backend", USER_B)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):          # nor move its own row to A
        cur.execute("UPDATE cases SET user_id=%s WHERE user_id=%s", (USER_A, USER_B))
    conn.rollback(); conn.close()
    for t in TABLES:                                                    # A still has everything
        conn, cur = as_role(pg_url, "authenticated", USER_A)
        cur.execute(f"SELECT count(*) FROM {t}")
        assert cur.fetchone()[0] >= 1, t
        conn.rollback(); conn.close()


@pytest.mark.parametrize("sql", [
    "UPDATE user_budget SET spent_usd = 0",
    "UPDATE case_budget SET spent_usd = 0",
    "UPDATE cases SET state='complete', urgent_rule_id=NULL",
    "INSERT INTO jobs (job_id,case_id,user_id,kind,state,created_at,updated_at) VALUES ('j','c',%(u)s,'analyze','queued',1,1)",
    "INSERT INTO share_links (token_hash,case_id,user_id,result_json,created_at,expires_at) VALUES ('h','c',%(u)s,'forged',1,9999999999)",
    "INSERT INTO checkpoints (case_id,user_id,step,input_hash,run_id,record_json,trace_json,status,seq,created_at) VALUES ('c',%(u)s,'s','h','r','{}','{}','done',1,1)",
    "INSERT INTO rate_events (user_id,bucket,ts) VALUES (%(u)s,'b',1)",
    "DELETE FROM rate_events", "DELETE FROM cases", "DELETE FROM share_links", "DELETE FROM runs",
    "UPDATE jobs SET state='done'", "UPDATE share_links SET revoked=0", "UPDATE rate_events SET ts=0",
])
def test_h9_end_user_role_cannot_write_control_tables_even_with_its_own_uid(pg, pg_url, sql):
    import psycopg
    seed(pg, USER_A)
    conn, cur = as_role(pg_url, "authenticated", USER_A)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        cur.execute(sql, {"u": USER_A})
    conn.rollback(); conn.close()


def test_h9_forged_share_cannot_be_created_or_served(pg, pg_url):
    import psycopg
    seed(pg, USER_A)
    conn, cur = as_role(pg_url, "authenticated", USER_A)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        cur.execute("INSERT INTO share_links (token_hash,case_id,user_id,result_json,created_at,expires_at) "
                    "VALUES (%s,'c',%s,'forged',1,9999999999)", (token_hash("forged-token"), USER_A))
    conn.rollback(); conn.close()
    assert Repo(pg).share_lookup("forged-token") is None


def test_h9_backend_role_needs_the_user_setting_and_anon_cannot_call_recovery(pg, pg_url):
    import psycopg
    seed(pg, USER_A)
    conn, cur = as_role(pg_url, "rohini_backend")                       # no rohini.uid set
    cur.execute("SELECT count(*) FROM cases")
    assert cur.fetchone()[0] == 0
    conn.rollback(); conn.close()
    for role in ("anon", "authenticated"):
        conn, cur = as_role(pg_url, role)
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cur.execute("SELECT * FROM public.list_unfinished_jobs()")
        conn.rollback(); conn.close()


def test_m6_non_superuser_login_role_runs_the_api_and_job_recovery(pg, pg_app_url, tmp_path):
    import psycopg
    import uuid
    with psycopg.connect(pg_app_url) as c:
        row = c.execute("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user").fetchone()
    assert row == (False, False)                                         # really cannot bypass RLS
    appdb = PgDb(pg_app_url)
    app = make_client(tmp_path, db=appdb)
    ua = str(uuid.uuid4())
    with TestClient(app) as c:
        cid = new_case(c, auth(ua))
        upload(c, cid, pdf(), headers=auth(ua))
        c.post(f"/v1/cases/{cid}/analyze", headers=auth(ua))
        wait_state(c, cid, ("awaiting_answers",), auth(ua))
    job = appdb.all("SELECT job_id FROM jobs WHERE case_id=?", (cid,), uid=ua)[0]["job_id"]
    appdb.run("UPDATE jobs SET state='running', attempts=1 WHERE job_id=?", (job,), uid=ua)
    appdb.run("UPDATE cases SET state='reading' WHERE id=?", (cid,), uid=ua)
    app2 = make_client(tmp_path, db=PgDb(pg_app_url), blob=app.state.service.blob)
    with TestClient(app2) as c:                                          # recovery found the job without BYPASSRLS
        wait_state(c, cid, ("awaiting_answers",), auth(ua))
        assert appdb.all("SELECT state FROM jobs WHERE job_id=?", (job,), uid=ua)[0]["state"] == "done"


def test_l5_rate_limit_is_exact_under_parallel_requests_on_postgres(pg):
    import threading
    import uuid
    uid = str(uuid.uuid4())
    repo = Repo(pg)
    results = []

    def hit():
        results.append(repo.rate_hit(uid, "b", 5, 60))
    ts = [threading.Thread(target=hit) for _ in range(20)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert results.count(None) == 5


def test_update_ownership_transfer_blocked(pg, pg_url):
    import psycopg
    seed(pg, USER_B)
    conn, cur = as_role(pg_url, "authenticated", USER_B)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        cur.execute("UPDATE cases SET user_id=%s", (USER_A,))
    conn.rollback(); conn.close()


def test_anon_and_unauthenticated_see_nothing(pg, pg_url):
    import psycopg
    seed(pg, USER_A)
    for t in TABLES:
        conn, cur = as_role(pg_url, "anon")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            cur.execute(f"SELECT * FROM {t}")
        conn.rollback(); conn.close()
        conn, cur = as_role(pg_url, "authenticated")                    # logged in role but no sub claim
        cur.execute(f"SELECT count(*) FROM {t}")
        assert cur.fetchone()[0] == 0, t
        conn.rollback(); conn.close()


def test_data_class_check_rejects_non_synthetic(pg, pg_url):
    import psycopg
    with pytest.raises(psycopg.errors.CheckViolation):
        pg.run("INSERT INTO cases (id,user_id,language,data_class,created_at,updated_at) VALUES ('x',%s,'en','real',1,1)"
               .replace("%s", "?"), (USER_A,), uid=USER_A)
    with pytest.raises(psycopg.errors.CheckViolation):
        pg.run("INSERT INTO cases (id,user_id,language,created_at,updated_at) VALUES ('y',?,'xx',1,1)", (USER_A,), uid=USER_A)


def test_share_lookup_function_is_the_only_public_path(pg, pg_url):
    import psycopg
    cid, tok = seed(pg, USER_A)
    repo = Repo(pg)
    assert json.loads(repo.share_lookup(tok)) == {"ok": 1}
    assert repo.share_lookup(tok + "x") is None
    conn, cur = as_role(pg_url, "anon")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        cur.execute("SELECT * FROM share_links")
    conn.rollback(); conn.close()
    assert repo.revoke_share(USER_A, cid, tok)
    assert repo.share_lookup(tok) is None
    t2, _ = repo.create_share(USER_A, cid, "{}", ttl_s=-5)             # already expired
    assert repo.share_lookup(t2) is None
    # stored hashed
    assert pg.all("SELECT 1 FROM share_links WHERE token_hash=?", (token_hash(t2),))
    assert not pg.all("SELECT 1 FROM share_links WHERE token_hash=?", (t2,))


def test_sqlstore_isolation_on_postgres(pg):
    seed(pg, USER_A)
    a, b = SqlStore(pg, USER_A), SqlStore(pg, USER_B)
    assert a.get_step(next(iter(pg.all("SELECT id FROM cases WHERE user_id=?", (USER_A,))))["id"], "reading", "h1")
    cid = pg.all("SELECT id FROM cases WHERE user_id=?", (USER_A,))[0]["id"]
    rid = "r" + cid
    assert b.get_step(cid, "reading", "h1") is None and b.latest_record(rid) is None and b.get_run(rid) is None
    assert b.delete_case(cid) == 0
    assert a.get_run(rid)["state"] == "running"


def test_api_end_to_end_on_postgres_with_two_users_and_deletion(pg, pg_url, tmp_path):
    import uuid
    USER_A, USER_B = str(uuid.uuid4()), str(uuid.uuid4())
    app = make_client(tmp_path, db=pg)
    with TestClient(app) as c:
        cid = run_full(c, auth(USER_A))
        assert c.get(f"/v1/cases/{cid}/result", headers=auth(USER_A)).json()["completeness"] == "complete"
        assert c.get(f"/v1/cases/{cid}", headers=auth(USER_B)).status_code == 404
        assert c.get("/v1/cases", headers=auth(USER_B)).json() == []
        sh = c.post(f"/v1/cases/{cid}/share", headers=auth(USER_A)).json()
        assert c.get(f"/v1/share/{sh['token']}").status_code == 200
        assert c.delete(f"/v1/cases/{cid}", headers=auth(USER_B)).status_code == 404
        assert c.delete(f"/v1/cases/{cid}", headers=auth(USER_A)).status_code == 204
        for t in ("cases", "documents", "record_items", "checkpoints", "runs", "jobs", "traces", "share_links", "case_budget"):
            col = "id" if t == "cases" else "case_id"
            assert pg.all(f"SELECT 1 FROM {t} WHERE {col}=?", (cid,)) == [], t
        assert app.state.service.blob.list(f"{USER_A}/{cid}") == []
        assert c.get(f"/v1/share/{sh['token']}").status_code == 404


def test_api_recovery_on_postgres(pg, pg_url, tmp_path):
    app = make_client(tmp_path, db=pg)
    with TestClient(app) as c:
        cid = new_case(c)
        upload(c, cid, pdf())
        c.post(f"/v1/cases/{cid}/analyze", headers=auth())
        wait_state(c, cid, ("awaiting_answers",))
    job = pg.all("SELECT job_id FROM jobs WHERE case_id=?", (cid,))[0]["job_id"]
    pg.run("UPDATE jobs SET state='running', attempts=1 WHERE job_id=?", (job,))
    pg.run("UPDATE cases SET state='reading' WHERE id=?", (cid,))
    app2 = make_client(tmp_path, db=pg, blob=app.state.service.blob)
    with TestClient(app2) as c:
        wait_state(c, cid, ("awaiting_answers",))
        assert pg.all("SELECT state FROM jobs WHERE job_id=?", (job,))[0]["state"] == "done"
