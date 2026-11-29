import json
import re
from pathlib import Path

import run as R
from dashboard import build as B

ROOT = Path(__file__).resolve().parent.parent
STUB = ROOT / "tests" / "stub"


def make_run(tmp_path, run_id="d1", configs="baseline_A,B_full,ablate_challenger"):
    assert R.main(["--configs", configs, "--only", "dev01,dev03,dev06", "--out-root", str(tmp_path), "--run-id", run_id,
                   "--pythonpath", str(STUB)]) == 0
    return tmp_path / run_id


def test_dashboard_is_offline_single_file_with_banner(tmp_path):
    rd = make_run(tmp_path)
    out = tmp_path / "d.html"
    assert B.main(["--runs", str(rd), "--packs", str(tmp_path / "nopacks"), "--out", str(out)]) == 0
    html = out.read_text(encoding="utf-8")
    assert "MOCK RUN = PLUMBING ONLY" in html
    assert not re.search(r"(src|href)=[\"']https?://", html) and "cdn" not in html.lower()
    assert "prefers-color-scheme: dark" in html and 'name="viewport"' in html
    blob = re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1)
    data = json.loads(blob.replace("<\\/", "</"))
    assert data["primary"]["mock"] is True and data["packs"]["written"] == 0 and data["packs"]["tested_known"] is False
    assert {s["name"] for s in data["steps"]} >= {"reading", "verify"}
    assert data["decisions"] and all(d["decision"] == "INCONCLUSIVE" for d in data["decisions"])


def test_dashboard_pack_coverage_and_versions_and_escaping(tmp_path):
    r1, r2 = make_run(tmp_path, "d1"), make_run(tmp_path, "d2", "baseline_A,B_full")
    packs = tmp_path / "sp"
    packs.mkdir()
    (packs / "a.json").write_text(json.dumps({"domain_id": "a", "tests": {}}))
    (tmp_path / "cfg.json").write_text(json.dumps({"enabled_packs": ["a"]}))
    d = B.build_data([r1, r2], packs, None, tmp_path / "cfg.json")
    assert d["packs"]["written"] == 1 and d["packs"]["enabled"] == 1 and d["packs"]["enabled_untested"] == ["a"]
    assert [r["run_id"] for r in d["versions"]["runs"]] == ["d1", "d2"]
    d["primary"]["run_id"] = "</script><b>x"
    html = B.render(d)
    assert html.count("</script>") == 2          # data tag + main script; injected one is escaped
