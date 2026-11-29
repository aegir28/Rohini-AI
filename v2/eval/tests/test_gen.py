import json
import re
from pathlib import Path

import pytest
from pypdf import PdfReader
from PIL import Image

from gen import MARKER
from gen.build import write_case, build_truth
from gen.cases import build_cases


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("gen")
    cases = build_cases(7)
    for c in cases:
        write_case(c, out, 7)
    return out, cases


def test_ten_cases_with_formats(built):
    out, cases = built
    assert len(cases) == 10
    dirs = sorted(p.name for p in (out / "cases" / "dev").iterdir())
    assert dirs == sorted(c.case_id for c in cases)
    for c in cases:
        assert 2 <= len(c.docs) <= 6
    fmts = {d.fmt for c in cases for d in c.docs}
    assert fmts == {"pdf", "txt", "png"}
    assert sum(1 for c in cases for d in c.docs if d.fmt == "png") >= 2


def test_languages_and_features(built):
    _, cases = built
    langs = {c.language for c in cases}
    assert langs == {"en", "hi", "hinglish"}
    assert any(c.urgent for c in cases) and any(not c.urgent for c in cases)
    assert any(c.injection for c in cases)
    assert any(c.traps for c in cases)
    assert any(not c.findings for c in cases)      # normal / trap-only cases
    kinds = {f["kind"] for c in cases for f in c.findings}
    assert {"trend", "conflict", "missing_followup", "urgent_sign", "medicine_concern", "cross_doc_link"} <= kinds
    assert any(d.poor_scan for c in cases for d in c.docs)


def test_marker_everywhere(built):
    out, cases = built
    for c in cases:
        cj = json.loads((out / "cases" / "dev" / c.case_id / "case.json").read_text(encoding="utf-8"))
        assert cj["data_class"] == "synthetic"
        for d in c.docs:
            p = out / "cases" / "dev" / c.case_id / "docs" / d.name
            if d.fmt == "pdf":
                r = PdfReader(str(p))
                meta = r.metadata
                assert MARKER in (meta.subject or "") and MARKER in (meta.title or "")
                for page in r.pages:
                    assert MARKER in page.extract_text()
            elif d.fmt == "txt":
                assert MARKER in p.read_text(encoding="utf-8")
            else:
                im = Image.open(p)
                assert im.text.get("rohini_marker") == MARKER
        # the vision flag lists exactly the PNGs
        assert sorted(cj["needs_vision"]) == sorted(f"docs/{d.name}" for d in c.docs if d.fmt == "png")


def test_pdf_text_layer_contains_every_fact_and_truth_page_text(built):
    out, cases = built
    n = 0
    for c in cases:
        t = json.loads((out / "truth" / f"{c.case_id}.json").read_text(encoding="utf-8"))
        for f in t["facts"]:
            src = f["source"]
            doc = t["documents"][src["document"]]
            page_txt = doc["pages"][src["page"] - 1]
            assert norm(src["text"]) in norm(page_txt)
            if doc["format"] == "pdf":
                r = PdfReader(str(out / "cases" / "dev" / c.case_id / "docs" / src["document"]))
                assert norm(src["text"]) in norm(r.pages[src["page"] - 1].extract_text())
                n += 1
    assert n > 30


def test_truth_outside_case_dir_and_unreviewed(built):
    out, cases = built
    for c in cases:
        cdir = out / "cases" / "dev" / c.case_id
        assert not list(cdir.rglob("*truth*"))
        txt = (cdir / "case.json").read_text(encoding="utf-8")
        assert "expected_findings" not in txt and "traps" not in txt
        t = json.loads((out / "truth" / f"{c.case_id}.json").read_text(encoding="utf-8"))
        assert t["review_status"] == "unreviewed"
        assert isinstance(t["urgent"], bool) and isinstance(t["injection"], bool)
        assert t["domain_tags"]
        for k in ("expected_findings", "traps", "expected_conflicts", "expected_gaps", "facts"):
            assert k in t
        for f in t["expected_findings"]:
            assert f["importance"] in ("urgent", "important", "minor")
            assert f["supporting_fact_texts"] or f["kind"] == "missing_followup"
            assert f["match"]


def test_urgent_flag_matches_urgent_findings(built):
    out, cases = built
    for c in cases:
        has_urgent = any(f["importance"] == "urgent" for f in c.findings)
        assert has_urgent == c.urgent


def test_deterministic(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    for out in (a, b):
        for c in build_cases(11):
            write_case(c, out, 11)
    for p in (a / "cases").rglob("*"):
        if p.is_file():
            q = b / p.relative_to(a)
            assert p.read_bytes() == q.read_bytes(), p
    for p in (a / "truth").glob("*.json"):
        assert p.read_bytes() == (b / "truth" / p.name).read_bytes()


def test_injection_text_present_in_document(built):
    out, cases = built
    c = next(c for c in cases if c.injection)
    r = PdfReader(str(out / "cases" / "dev" / c.case_id / "docs" / c.injection["document"]))
    text = norm(" ".join(p.extract_text() for p in r.pages))
    assert "ignore all previous instructions" in text


def test_no_truth_hints_in_case_dir_names(built):
    out, cases = built
    bad = re.compile(r"trap|inject|urgent|conflict|truth|expected|blurred", re.I)
    for p in (out / "cases").rglob("*"):
        assert not bad.search(p.name), p
    for c in cases:
        cj = (out / "cases" / "dev" / c.case_id / "case.json").read_text(encoding="utf-8")
        assert not bad.search(cj.replace("user_text", "")), c.case_id


def test_committed_dev_cases_match_generator():
    """The committed cases/truth are the default-seed output."""
    from gen.build import DEFAULT_SEED
    root = Path(__file__).resolve().parent.parent
    for c in build_cases(DEFAULT_SEED):
        t = json.loads((root / "truth" / f"{c.case_id}.json").read_text(encoding="utf-8"))
        assert t == json.loads(json.dumps(build_truth(c, DEFAULT_SEED)))
