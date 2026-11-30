import io
import time
import uuid

import jwt
from fastapi.testclient import TestClient

from rohini.api.app import create_app
from rohini.api.service import ApiSettings
from rohini.auth import JwtVerifier
from rohini.blobstore import LocalBlobStore
from rohini.db import SqliteDb
from tests.helpers import M, PACKS_DIR
from tests.pdfmaker import make_pdf

SECRET = "test-only-secret-0123456789-abcdefghijklmnop"
USER_A = "11111111-1111-4111-8111-111111111111"
USER_B = "22222222-2222-4222-8222-222222222222"


def token(sub=USER_A, *, aud="authenticated", exp_in=3600, secret=SECRET, alg="HS256", extra=None):
    payload = {"sub": sub, "aud": aud, "exp": int(time.time()) + exp_in, "role": "authenticated"}
    payload.update(extra or {})
    return jwt.encode(payload, secret, algorithm=alg)


def auth(sub=USER_A, **kw):
    return {"Authorization": f"Bearer {token(sub, **kw)}"}


LAB1 = [f"Lab report ({M})", "Date: 05/01/2024", "Hemoglobin  11.9 g/dL  12.0-15.5", "Creatinine  1.1 mg/dL  0.6-1.2"]
LAB2 = [f"Lab report ({M})", "Date: 12/03/2024", "Hemoglobin  9.8 g/dL  12.0-15.5  L",
        "Creatinine  1.8 mg/dL  0.6-1.2  H", "Tab Metformin 500 mg BD"]


def pdf(lines=None, title=M):
    return make_pdf([lines or LAB2], title=title)


def make_client(tmp_path, *, settings=None, gateway_factory=None, db=None, blob=None, verifier=None):
    s = settings or ApiSettings(packs_dir=str(PACKS_DIR))
    app = create_app(s, db=db or SqliteDb(":memory:"), blob=blob or LocalBlobStore(tmp_path / "files"),
                     verifier=verifier or JwtVerifier(secret=SECRET), gateway_factory=gateway_factory)
    return app


def wait_state(c, cid, states, headers=None, timeout=15):
    headers = headers or auth()
    end = time.time() + timeout
    last = None
    while time.time() < end:
        last = c.get(f"/v1/cases/{cid}", headers=headers).json()
        if last.get("state") in states:
            return last
        time.sleep(0.02)
    raise AssertionError(f"timeout waiting for {states}, last={last}")


def new_case(c, headers=None, language="en"):
    r = c.post("/v1/cases", json={"language": language}, headers=headers or auth())
    assert r.status_code == 201, r.text
    return r.json()["id"]


def upload(c, cid, data, name="r.pdf", headers=None):
    return c.post(f"/v1/cases/{cid}/documents", files={"file": (name, io.BytesIO(data))}, headers=headers or auth())


def run_full(c, headers=None, language="en", docs=None):
    h = headers or auth()
    cid = new_case(c, h, language)
    for i, d in enumerate(docs or [pdf(LAB1), pdf(LAB2)]):
        assert upload(c, cid, d, f"r{i}.pdf", h).status_code == 201
    assert c.post(f"/v1/cases/{cid}/analyze", json={"goal_text": "understand"}, headers=h).status_code == 202
    wait_state(c, cid, ("awaiting_answers",), h)
    qs = c.get(f"/v1/cases/{cid}/questions", headers=h).json()
    r = c.post(f"/v1/cases/{cid}/answers", json={"answers": [
        {"question_id": qs[0]["id"], "choice_ids": ["understand"]}]}, headers=h)
    assert r.status_code == 202, r.text
    wait_state(c, cid, ("complete", "incomplete"), h)
    return cid
