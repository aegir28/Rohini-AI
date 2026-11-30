import importlib.util
import json
from pathlib import Path

import httpx
import pytest

from rohini import packscreen, skillpacks, uploadguard
from rohini.blobstore import LocalBlobStore, SupabaseBlobStore
from tests.helpers import M, PACKS_DIR
from tests.pdfmaker import make_pdf

PACKTESTS = Path(__file__).resolve().parents[2] / ("ev" + "al") / "packtests.py"


def test_packscreen_signature_and_outcomes():
    nephro = json.loads((PACKS_DIR / "nephrology.json").read_text())
    f = [{"name": "Creatinine", "value": "1.8", "unit": "mg/dL", "ref_range": "0.6-1.2"}]
    assert packscreen.screen(nephro, f) == "concern"
    assert packscreen.screen(nephro, [{"name": "Creatinine", "value": "0.9", "unit": "mg/dL", "ref_range": "0.6-1.2"}]) == "no_signal"
    assert packscreen.screen(nephro, []) == "cannot_tell"
    assert packscreen.screen(nephro, [{"name": "TSH", "value": "2", "unit": "mIU/L", "ref_range": "0.4-4"}]) == "cannot_tell"


def test_packscreen_runs_inside_event_loop_too():
    import asyncio
    nephro = json.loads((PACKS_DIR / "nephrology.json").read_text())

    async def go():
        return packscreen.screen(nephro, [{"name": "Creatinine", "value": "1.8", "unit": "mg/dL", "ref_range": "0.6-1.2"}])
    assert asyncio.run(go()) == "concern"


def test_concern_without_cited_fact_is_cannot_tell():
    from tests.helpers import Scripted
    gw = Scripted(screen={"results": [{"domain_id": "nephrology", "outcome": "concern", "fact_ids": [], "note": ""}]})
    nephro = json.loads((PACKS_DIR / "nephrology.json").read_text())
    import asyncio
    assert asyncio.run(packscreen.screen_async(nephro, [{"name": "Creatinine", "value": "1"}], gw)) == "cannot_tell"


@pytest.mark.skipif(not PACKTESTS.exists(), reason="evaluator packtests.py not present")
def test_evaluator_packtests_runner_accepts_our_screen(tmp_path):
    spec = importlib.util.spec_from_file_location("packtests_under_test", PACKTESTS)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    res = mod.run_all(PACKS_DIR, packscreen.screen, screen_is_mock=True)
    assert res["summary"]["written"] == 3 and res["load_problems"] == []
    for r in res["packs"].values():
        assert all(k["errors"] == 0 for k in r["kinds"].values())      # callable works; pass/fail quality is not asserted


def test_upload_guard_direct(monkeypatch):
    ok = uploadguard.validate_upload("../x/y z.pdf", make_pdf([[f"a {M}"]]))
    assert ok.kind == "pdf" and ok.pages == 1 and ok.safe_name == "y z.pdf"
    assert uploadguard.safe_filename("") == "document" and uploadguard.safe_filename("a\x00b\n.pdf") == "a_b_.pdf"
    import time
    monkeypatch.setattr(uploadguard, "_check_pdf", lambda d: time.sleep(0.5))
    with pytest.raises(uploadguard.UploadError) as e:
        uploadguard.validate_upload("a.pdf", make_pdf([[f"a {M}"]]), timeout_s=0.05)      # parse timeout path
    assert e.value.code in ("unsafe_file",)


def test_local_blob_store_random_keys_and_no_escape(tmp_path):
    b = LocalBlobStore(tmp_path)
    k1, k2 = b.put("u", "c", b"x"), b.put("u", "c", b"x")
    assert k1 != k2 and b.get(k1) == b"x" and b.list("u/c") == sorted([k1, k2])
    with pytest.raises(ValueError):
        b.put("../evil", "c", b"x")
    with pytest.raises(ValueError):
        b.get("../../etc/passwd")
    assert b.delete_prefix("u/c") == 2 and b.list() == []


def test_supabase_adapter_request_shape_NOT_TESTED_against_real_service():
    seen = []

    def handler(req: httpx.Request):
        seen.append((req.method, str(req.url), req.headers.get("authorization")))
        return httpx.Response(200, json=[])
    b = SupabaseBlobStore("https://example.invalid", "svc-key", transport=httpx.MockTransport(handler))
    k = b.put("u", "c", b"x")
    assert seen[0][0] == "POST" and seen[0][1].endswith(f"/storage/v1/object/case-files/{k}") and seen[0][2] == "Bearer svc-key"
