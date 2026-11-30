"""Contract-drift proof: record REAL backend responses as JSON fixtures for the Android JVM tests.

Runs the real FastAPI app in-process (mock gateway, local-disk blob store, SQLite, test JWT secret) exactly like
v2/backend/tests/apihelpers.py, drives a full flow and saves every response body to
v2/android/app/src/test/resources/contract/<name>.json (plus _index.json with method, path and HTTP status).

  PYTHONPATH=v2/backend python3 v2/android/tools/gen_contract_fixtures.py           # (re)write fixtures
  PYTHONPATH=v2/backend python3 v2/android/tools/gen_contract_fixtures.py --check   # exit 1 if the SHAPE changed

--check regenerates into a temp dir and compares shapes (keys and JSON types, not values such as ids or times).
No network, no paid calls, synthetic data only. The backend is only imported, never edited.
"""
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "app" / "src" / "test" / "resources" / "contract"
BACKEND_TESTS_FIX = HERE.parent.parent / "backend" / "tests" / "fixtures" / "case_tiny" / "docs"


def shape(v):
    """Keys and JSON types only. Lists use the union of their element shapes."""
    if isinstance(v, dict):
        return {k: shape(x) for k, x in sorted(v.items())}
    if isinstance(v, list):
        merged = {}
        for x in v:
            s = shape(x)
            if isinstance(s, dict):
                merged = {**merged, **s} if isinstance(merged, dict) else s
            else:
                merged = s if not merged else merged
        return [merged] if v else []
    if v is None:
        return "null"
    return type(v).__name__


class Recorder:
    def __init__(self, out):
        self.out = Path(out)
        self.out.mkdir(parents=True, exist_ok=True)
        self.index = {}

    def save(self, name, resp, method, path):
        try:
            body = resp.json() if resp.content else None
        except ValueError:
            body = None
        (self.out / f"{name}.json").write_text(json.dumps(body, indent=2, sort_keys=True, ensure_ascii=False) + "\n", encoding="utf-8")
        self.index[name] = {"method": method, "path": path, "status": resp.status_code}
        return body

    def finish(self):
        (self.out / "_index.json").write_text(json.dumps(self.index, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def generate(out):
    from fastapi.testclient import TestClient
    from rohini.api.service import ApiSettings
    from tests.apihelpers import USER_A, USER_B, auth, make_client, new_case, pdf, run_full, upload, wait_state
    from tests.helpers import M, PACKS_DIR

    rec = Recorder(out)
    tmp = Path(tempfile.mkdtemp(prefix="rohini-fixtures-"))

    # ---- full happy flow ----
    with TestClient(make_client(tmp / "a")) as c:
        h = auth()
        rec.save("health", c.get("/v1/health"), "GET", "/v1/health")
        r = c.post("/v1/cases", json={"language": "en"}, headers=h)
        cid = rec.save("case_created", r, "POST", "/v1/cases")["id"]
        data = (BACKEND_TESTS_FIX / "lab_mar_and_rx.pdf").read_bytes()
        r = upload(c, cid, data, "lab_mar_and_rx.pdf", h)
        rec.save("document_upload", r, "POST", "/v1/cases/{id}/documents")
        rec.save("documents_list", c.get(f"/v1/cases/{cid}/documents", headers=h), "GET", "/v1/cases/{id}/documents")
        r = c.post(f"/v1/cases/{cid}/analyze", json={"goal_text": "understand my reports"}, headers=h)
        rec.save("analyze", r, "POST", "/v1/cases/{id}/analyze")
        # result before it is ready -> 409 case_not_ready
        rec.save("error_case_not_ready", c.get(f"/v1/cases/{cid}/result", headers=h), "GET", "/v1/cases/{id}/result")
        wait_state(c, cid, ("awaiting_answers",), h)
        rec.save("case_awaiting", c.get(f"/v1/cases/{cid}", headers=h), "GET", "/v1/cases/{id}")
        rec.save("status_awaiting", c.get(f"/v1/cases/{cid}/status", headers=h), "GET", "/v1/cases/{id}/status")
        facts = rec.save("facts", c.get(f"/v1/cases/{cid}/facts", headers=h), "GET", "/v1/cases/{id}/facts")
        qs = rec.save("questions", c.get(f"/v1/cases/{cid}/questions", headers=h), "GET", "/v1/cases/{id}/questions")
        if facts:
            r = c.patch(f"/v1/cases/{cid}/facts/{facts[0]['id']}", json={"action": "confirm"}, headers=h)
            rec.save("patch_fact", r, "PATCH", "/v1/cases/{id}/facts/{factId}")
        r = c.post(f"/v1/cases/{cid}/answers", json={"answers": [
            {"question_id": qs[0]["id"], "choice_ids": ["understand"]}] + [
            {"question_id": q["id"], "skipped": True} for q in qs[1:]]}, headers=h)
        rec.save("answers", r, "POST", "/v1/cases/{id}/answers")
        wait_state(c, cid, ("complete", "incomplete"), h)
        rec.save("case_complete", c.get(f"/v1/cases/{cid}", headers=h), "GET", "/v1/cases/{id}")
        rec.save("status_complete", c.get(f"/v1/cases/{cid}/status", headers=h), "GET", "/v1/cases/{id}/status")
        rec.save("result", c.get(f"/v1/cases/{cid}/result", headers=h), "GET", "/v1/cases/{id}/result")
        rec.save("case_list", c.get("/v1/cases", headers=h), "GET", "/v1/cases")
        rec.save("chat", c.post(f"/v1/cases/{cid}/chat", json={"message": "What does my creatinine value say?"}, headers=h),
                 "POST", "/v1/cases/{id}/chat")
        r = c.post(f"/v1/cases/{cid}/share", headers=h)
        share = rec.save("share_create", r, "POST", "/v1/cases/{id}/share")
        rec.save("share_public", c.get(f"/v1/share/{share['token']}"), "GET", "/v1/share/{token}")
        rec.save("share_revoke", c.delete(f"/v1/cases/{cid}/share/{share['token']}", headers=h), "DELETE", "/v1/cases/{id}/share/{token}")
        rec.save("retry", c.post(f"/v1/cases/{cid}/retry", headers=h), "POST", "/v1/cases/{id}/retry")
        # errors that need this app
        rec.save("error_unauthorized", c.get("/v1/cases"), "GET", "/v1/cases")
        rec.save("error_forbidden_not_found", c.get(f"/v1/cases/{cid}", headers=auth(USER_B)), "GET", "/v1/cases/{id}")
        rec.save("error_validation", c.post("/v1/cases", json={"language": "fr"}, headers=h), "POST", "/v1/cases")
        c2 = new_case(c, h)
        rec.save("error_unsupported_type", upload(c, c2, b"plain text " + M.encode(), "a.txt", h), "POST", "/v1/cases/{id}/documents")
        rec.save("error_file_too_large", upload(c, c2, b"%PDF-1.4\n" + b"0" * (10 * 1024 * 1024 + 10), "big.pdf", h), "POST", "/v1/cases/{id}/documents")
        rec.save("error_not_synthetic", upload(c, c2, pdf(["Hemoglobin 9.8 g/dL 12-15"], title="real"), "real.pdf", h), "POST", "/v1/cases/{id}/documents")
        rec.save("error_unsafe_file", upload(c, c2, b"%PDF-1.4 garbage", "bad.pdf", h), "POST", "/v1/cases/{id}/documents")
        rec.save("case_deleted", c.delete(f"/v1/cases/{c2}", headers=h), "DELETE", "/v1/cases/{id}")
        c3 = new_case(c, h)
        for i in range(15):
            upload(c, c3, pdf([f"Lab {i} ({M})", f"Creatinine 1.{i} mg/dL 0.6-1.2"]), f"f{i}.pdf", h)
        rec.save("error_too_many_files", upload(c, c3, pdf(["z", M]), "z.pdf", h), "POST", "/v1/cases/{id}/documents")

    # ---- urgent case (critical potassium) ----
    with TestClient(make_client(tmp / "u")) as c:
        h = auth()
        cid = run_full(c, docs=[pdf([f"Lab ({M})", "Date: 12/03/2024", "Potassium  7.2 mmol/L  3.5-5.1  H"])])
        rec.save("urgent_case", c.get(f"/v1/cases/{cid}", headers=h), "GET", "/v1/cases/{id}")
        rec.save("urgent_status", c.get(f"/v1/cases/{cid}/status", headers=h), "GET", "/v1/cases/{id}/status")
        rec.save("urgent_result", c.get(f"/v1/cases/{cid}/result", headers=h), "GET", "/v1/cases/{id}/result")
        rec.save("urgent_chat", c.post(f"/v1/cases/{cid}/chat", json={"message": "I have chest pain and shortness of breath"}, headers=h),
                 "POST", "/v1/cases/{id}/chat")
        rec.save("urgent_documents", c.get(f"/v1/cases/{cid}/documents", headers=h), "GET", "/v1/cases/{id}/documents")

    # ---- rate limit ----
    s = ApiSettings(packs_dir=str(PACKS_DIR), rate_limits={"upload": 2, "analyze": 20, "chat": 30, "write": 100, "read": 100})
    with TestClient(make_client(tmp / "r", settings=s)) as c:
        cid = new_case(c)
        upload(c, cid, pdf())
        upload(c, cid, pdf(["a", M, "Creatinine 1.0 mg/dL 0.6-1.2"]))
        rec.save("error_rate_limited", upload(c, cid, pdf(["b", M, "Creatinine 1.1 mg/dL 0.6-1.2"])), "POST", "/v1/cases/{id}/documents")

    # ---- budget exhausted (user budget 0) ----
    s = ApiSettings(packs_dir=str(PACKS_DIR), user_budget_usd=0.0)
    with TestClient(make_client(tmp / "b", settings=s)) as c:
        cid = new_case(c)
        upload(c, cid, pdf())
        rec.save("error_budget_exhausted", c.post(f"/v1/cases/{cid}/analyze", headers=auth()), "POST", "/v1/cases/{id}/analyze")

    rec.finish()
    return rec.index


def shapes_of(directory):
    return {p.name: shape(json.loads(p.read_text(encoding="utf-8"))) for p in sorted(Path(directory).glob("*.json"))}


def main(argv):
    if "--check" in argv:
        with tempfile.TemporaryDirectory() as t:
            generate(t)
            new, old = shapes_of(t), shapes_of(OUT)
        problems = []
        for n in sorted(set(new) | set(old)):
            if n not in old:
                problems.append(f"new fixture not committed: {n}")
            elif n not in new:
                problems.append(f"fixture no longer produced: {n}")
            elif new[n] != old[n]:
                problems.append(f"shape changed: {n}")
        if problems:
            print("CONTRACT DRIFT (backend output shape differs from committed fixtures). Regenerate and review:", *problems, sep="\n  ")
            return 1
        print("contract fixtures: shapes match the real backend:", len(new), "files")
        return 0
    if OUT.exists():
        for p in OUT.glob("*.json"):
            p.unlink()
    index = generate(OUT)
    print("wrote", len(index), "fixtures to", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
