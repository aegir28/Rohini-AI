import json
from pathlib import Path

import packtests as P


def pack(did="cardiology", **tests):
    t = {"relevant": [{"facts": ["chest pain on exertion"], "expected": "concern"}],
         "irrelevant": [{"facts": ["knee x-ray normal"], "expected": "no_signal"}],
         "unclear": [{"facts": [], "expected": "cannot_tell"}],
         "trap": [{"facts": ["old normal ECG"], "expected": "no_signal"}]}
    t.update(tests)
    return {"domain_id": did, "name": did, "version": "0.1", "status": "unreviewed", "warning_signs": ["chest pain"], "tests": t}


def perfect(pk, facts):
    return P.keyword_screen(pk, facts)


def test_all_four_kinds_pass_means_tested():
    r = P.run_pack_tests(pack(), perfect)
    assert r["tested"] is True and all(k["pass"] for k in r["kinds"].values())
    assert r["kinds"]["relevant"] == {"n": 1, "passed": 1, "failed": [], "errors": 0, "pass": True}


def test_one_failing_kind_means_not_tested():
    def screen(pk, facts):
        return "concern"           # flags everything: trap and irrelevant fail
    r = P.run_pack_tests(pack(), screen)
    assert r["tested"] is False
    assert r["kinds"]["relevant"]["pass"] and not r["kinds"]["irrelevant"]["pass"] and not r["kinds"]["trap"]["pass"]
    assert r["kinds"]["trap"]["failed"][0] == {"index": 0, "expected": "no_signal", "got": "concern", "error": None, "expected_defaulted": False}


def test_missing_kind_means_not_tested_even_if_others_pass():
    pk = pack(trap=[])
    r = P.run_pack_tests(pk, perfect)
    assert r["kinds"]["trap"]["pass"] is False and r["kinds"]["trap"]["n"] == 0 and r["tested"] is False
    pk = pack()
    del pk["tests"]["unclear"]
    assert P.run_pack_tests(pk, perfect)["tested"] is False


def test_screen_exception_and_invalid_outcome_fail_without_text():
    def boom(pk, facts):
        raise RuntimeError("patient text here")
    r = P.run_pack_tests(pack(), boom)
    assert r["tested"] is False and r["kinds"]["relevant"]["errors"] == 1
    assert "patient text" not in json.dumps(r)
    r = P.run_pack_tests(pack(), lambda pk, f: "maybe")
    assert r["kinds"]["relevant"]["failed"][0]["error"] == "invalid_outcome"
    assert P.run_pack_tests(pack(), lambda pk, f: {"outcome": "concern"})["kinds"]["relevant"]["pass"]


def test_expected_defaults_per_kind():
    pk = pack(relevant=[{"facts": ["chest pain"]}], trap=[{"facts": ["old normal ECG"]}])
    r = P.run_pack_tests(pk, perfect)
    assert r["tested"] is True
    r2 = P.run_pack_tests(pk, lambda p, f: "cannot_tell")
    assert r2["kinds"]["relevant"]["failed"][0]["expected_defaulted"] is True


def test_run_all_writes_pack_results(tmp_path):
    d = tmp_path / "skillpacks"
    d.mkdir()
    (d / "cardiology.json").write_text(json.dumps(pack("cardiology")))
    (d / "nephrology.json").write_text(json.dumps(pack("nephrology", trap=[{"facts": ["chest pain"], "expected": "no_signal"}])))
    (d / "broken.json").write_text("{not json")
    (d / "nodomain.json").write_text("{}")
    out = tmp_path / "o" / "pack_results.json"
    res = P.run_all(d, perfect, out, screen_is_mock=True)
    on_disk = json.loads(out.read_text())
    assert on_disk["summary"] == {"written": 2, "tested": 1, "by_kind_pass": {"relevant": 2, "irrelevant": 2, "unclear": 2, "trap": 1}}
    assert on_disk["packs"]["cardiology"]["tested"] and not on_disk["packs"]["nephrology"]["tested"]
    assert {p["file"] for p in on_disk["load_problems"]} == {"broken.json", "nodomain.json"}
    assert res["screen_is_mock"] and "plumbing only" in on_disk["note"]


def test_missing_pack_dir_is_empty_not_error(tmp_path):
    res = P.run_all(tmp_path / "nope", perfect)
    assert res["summary"]["written"] == 0 and res["summary"]["tested"] == 0


def test_coverage_counts_and_policy_violation(tmp_path):
    d = tmp_path / "sp"
    d.mkdir()
    for i in ("a", "b", "c"):
        (d / f"{i}.json").write_text(json.dumps(pack(i)))
    results = P.run_all(d, lambda pk, f: perfect(pk, f) if pk["domain_id"] != "c" else "concern", None)
    c = P.coverage(d, results, enabled_packs=["a", "c"])
    assert (c["written"], c["tested"], c["enabled"]) == (3, 2, 2)
    assert c["enabled_untested"] == ["c"]
    c2 = P.coverage(d, None, None)
    assert c2["tested_known"] is False and c2["enabled"] is None and c2["tested"] == 0
    assert P.coverage(tmp_path / "none", None, [])["written"] == 0


def test_cli_openai_gateway_refused_without_gates(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("ROHINI_ALLOW_PAID", raising=False)
    base = ["--packs", str(tmp_path), "--out", str(tmp_path / "r.json"), "--gateway", "openai", "--screen", "packtests:keyword_screen"]
    assert P.main(base) == 2
    assert "REFUSED" in capsys.readouterr().err and not (tmp_path / "r.json").exists()
    monkeypatch.setenv("ROHINI_ALLOW_PAID", "1")
    assert P.main(base + ["--paid"]) == 2                      # no budget


def test_real_backend_screen_with_mock_gateway_is_labelled_mock(tmp_path):
    import sys
    import pytest
    backend = Path(__file__).resolve().parent.parent.parent / "backend"
    if not backend.exists():
        pytest.skip("backend not present")
    sys.path.append(str(backend))
    d = tmp_path / "sp"
    d.mkdir()
    (d / "c.json").write_text(json.dumps(pack("cardiology")))
    out = tmp_path / "r.json"
    assert P.main(["--packs", str(d), "--out", str(out), "--screen", "rohini.packscreen:screen"]) == 0
    res = json.loads(out.read_text())
    assert res["screen_is_mock"] is True and "plumbing only" in res["note"]


def test_keyword_screen_and_cli(tmp_path, capsys):
    pk = pack()
    assert P.keyword_screen(pk, []) == "cannot_tell"
    assert P.keyword_screen(pk, ["chest pain today"]) == "concern"
    assert P.keyword_screen(pk, [{"name": "knee"}]) == "no_signal"
    d = tmp_path / "sp"
    d.mkdir()
    (d / "x.json").write_text(json.dumps(pack("x")))
    assert P.main(["--packs", str(d), "--out", str(tmp_path / "r.json")]) == 0
    assert "MOCK screen" in capsys.readouterr().out
