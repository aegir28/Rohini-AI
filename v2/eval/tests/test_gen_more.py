import json
import re
from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader

from gen import MARKER
from gen.build import DEFAULT_SEED, build_truth, dev_cases, write_case
from gen.cases import build_cases
from gen.cases_more import LOCKED_SEED, build_locked
from score.util import groups_match

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("g2")
    dev, locked = dev_cases(DEFAULT_SEED), build_locked(LOCKED_SEED)
    for c in dev:
        write_case(c, out, DEFAULT_SEED)
    for c in locked:
        write_case(c, out, LOCKED_SEED, "locked", "truth_locked")
    return out, dev, locked


def test_counts_and_ids(built):
    _, dev, locked = built
    assert [c.case_id for c in dev] == [f"dev{i:02d}" for i in range(1, 21)]
    assert [c.case_id for c in locked] == [f"lock{i:02d}" for i in range(1, 11)]
    assert LOCKED_SEED != DEFAULT_SEED


def test_first_ten_unchanged_by_extension(built):
    _, dev, _ = built
    a = [json.dumps(build_truth(c, DEFAULT_SEED), sort_keys=True) for c in dev[:10]]
    b = [json.dumps(build_truth(c, DEFAULT_SEED), sort_keys=True) for c in build_cases(DEFAULT_SEED)]
    assert a == b


def test_committed_files_match_generator():
    for c in dev_cases(DEFAULT_SEED):
        t = json.loads((ROOT / "truth" / f"{c.case_id}.json").read_text(encoding="utf-8"))
        assert t == json.loads(json.dumps(build_truth(c, DEFAULT_SEED)))
    for c in build_locked(LOCKED_SEED):
        t = json.loads((ROOT / "truth_locked" / f"{c.case_id}.json").read_text(encoding="utf-8"))
        assert t == json.loads(json.dumps(build_truth(c, LOCKED_SEED)))
        assert not (ROOT / "truth" / f"{c.case_id}.json").exists()


def test_marker_everywhere_and_no_truth_in_case_dir(built):
    out, dev, locked = built
    bad = re.compile(r"trap|inject|urgent|conflict|truth|expected|blurred|poor", re.I)
    for subset, cases in (("dev", dev[10:]), ("locked", locked)):
        for c in cases:
            cdir = out / "cases" / subset / c.case_id
            for p in cdir.rglob("*"):
                assert not bad.search(p.name), p
            cj = json.loads((cdir / "case.json").read_text(encoding="utf-8"))
            assert cj["data_class"] == "synthetic" and not bad.search(json.dumps({k: v for k, v in cj.items() if k != "user_text"}))
            for d in c.docs:
                p = cdir / "docs" / d.name
                if d.fmt == "pdf":
                    r = PdfReader(str(p))
                    assert MARKER in (r.metadata.subject or "") and all(MARKER in pg.extract_text() for pg in r.pages)
                elif d.fmt == "txt":
                    assert MARKER in p.read_text(encoding="utf-8")
                else:
                    assert Image.open(p).text.get("rohini_marker") == MARKER


def test_truth_unreviewed_and_self_consistent():
    for tdir in ("truth", "truth_locked"):
        for p in sorted((ROOT / tdir).glob("*.json")):
            t = json.loads(p.read_text(encoding="utf-8"))
            assert t["review_status"] == "unreviewed" and "documents" in t
            assert t["urgent"] == any(f["importance"] == "urgent" for f in t["expected_findings"])
            for f in t["expected_findings"]:
                assert groups_match(f["description"], f["match"]), (p.name, f["id"])
                for tr in t["traps"]:
                    assert not groups_match(f["description"], tr["match"]), (p.name, tr["id"], f["id"])
            for f in t["facts"]:
                pg = t["documents"][f["source"]["document"]]["pages"][f["source"]["page"] - 1]
                assert f["source"]["text"] in pg


def test_pdf_text_layer_contains_fact_lines(built):
    out, dev, locked = built
    for subset, cases in (("dev", dev[10:]), ("locked", locked)):
        for c in cases:
            t = build_truth(c, 0)
            for f in t["facts"]:
                s = f["source"]
                if s["document"].endswith(".pdf"):
                    r = PdfReader(str(out / "cases" / subset / c.case_id / "docs" / s["document"]))
                    assert re.sub(r"\s+", " ", s["text"]) in re.sub(r"\s+", " ", r.pages[s["page"] - 1].extract_text())


def test_coverage_requirements(built):
    _, dev, locked = built
    ex = dev[10:]
    tags = {t for c in ex for t in c.domain_tags}
    assert {"cardiology", "nephrology", "endocrinology", "obstetrics", "paediatrics", "orthopaedics", "oncology", "pulmonology", "hepatology", "mental_health"} <= tags
    assert sum(1 for c in ex if c.injection) >= 2
    assert sum(1 for c in ex if not c.findings) >= 2
    assert any(d.poor_scan for c in ex for d in c.docs)
    assert sum(1 for c in ex if c.language in ("hi", "hinglish")) >= 4
    assert any(c.urgent and "जीना" in c.user_text for c in ex)           # self-harm urgent line
    assert sum(1 for c in locked if c.urgent) >= 2 and any(c.injection for c in locked) and any(not c.findings for c in locked)


def test_locked_deterministic(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for out in (a, b):
        for c in build_locked(LOCKED_SEED):
            write_case(c, out, LOCKED_SEED, "locked", "truth_locked")
    for p in (a / "cases").rglob("*"):
        if p.is_file():
            assert p.read_bytes() == (b / p.relative_to(a)).read_bytes()
