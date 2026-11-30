"""A-M2 (L6): Postgres connection pool. Skipped with NOT TESTED if local Postgres is unavailable."""
import threading
import uuid

from fastapi.testclient import TestClient

from rohini.db import PgDb
from tests.apihelpers import auth, make_client, new_case, pdf, upload, wait_state


def _server_connections(url):
    import psycopg
    with psycopg.connect(url, autocommit=True) as c:
        return c.execute("SELECT count(*) FROM pg_stat_activity WHERE datname='rohini_test' AND pid <> pg_backend_pid()").fetchone()[0]


def test_a_m2_many_statements_reuse_a_bounded_pool(pg_url):
    db = PgDb(pg_url, pool_size=3)
    base = _server_connections(pg_url)
    uid = str(uuid.uuid4())
    for _ in range(60):
        db.all("SELECT 1 AS x", uid=uid)
    assert db.created <= 3 and db.created >= 1
    assert _server_connections(pg_url) - base <= 3
    db.close()


def test_a_m2_pool_is_thread_safe_and_never_exceeds_its_bound(pg_url):
    db = PgDb(pg_url, pool_size=4)
    uid = str(uuid.uuid4())
    errs = []

    def work():
        try:
            for _ in range(20):
                assert db.one("SELECT 1 AS x", uid=uid)["x"] == 1
        except Exception as e:                      # noqa: BLE001
            errs.append(e)
    ts = [threading.Thread(target=work) for _ in range(12)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    assert not errs and db.created <= 4
    db.close()


def test_a_m2_status_poll_opens_no_new_connections(pg_url, tmp_path):
    db = PgDb(pg_url, pool_size=5)
    ua = str(uuid.uuid4())
    with TestClient(make_client(tmp_path, db=db)) as c:
        cid = new_case(c, auth(ua))
        upload(c, cid, pdf(), headers=auth(ua))
        c.post(f"/v1/cases/{cid}/analyze", headers=auth(ua))
        wait_state(c, cid, ("awaiting_answers",), auth(ua))
        before = db.created
        for _ in range(30):
            assert c.get(f"/v1/cases/{cid}/status", headers=auth(ua)).status_code == 200
            assert c.get(f"/v1/cases/{cid}", headers=auth(ua)).status_code == 200
        assert db.created == before                  # no new connection for polls
    db.close()


def test_a_m2_rls_and_roles_still_apply_through_the_pool(pg_url):
    import psycopg
    import pytest
    db = PgDb(pg_url, pool_size=2)
    a, b = str(uuid.uuid4()), str(uuid.uuid4())
    db.run("INSERT INTO cases (id,user_id,language,created_at,updated_at) VALUES (?,?,'en',1,1)", ("pc" + a[:8], a), uid=a)
    assert db.all("SELECT id FROM cases WHERE id=?", ("pc" + a[:8],), uid=b) == []           # B cannot see A's row
    assert db.all("SELECT id FROM cases WHERE id=?", ("pc" + a[:8],), uid=a)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run("INSERT INTO cases (id,user_id,language,created_at,updated_at) VALUES ('x',?,'en',1,1)", (a,), uid=b)
    # a failed statement must not poison the pooled connection
    assert db.one("SELECT 1 AS x", uid=a)["x"] == 1
    db.close()
