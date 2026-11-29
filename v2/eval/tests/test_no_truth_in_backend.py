"""Guard: backend code must never read the hidden truth. Skips while v2/backend does not exist in this worktree."""
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2] / "backend"
BAD = re.compile(r"eval/truth|eval\\truth|[\"']truth[\"']\s*/|truth_dir|ROHINI_TRUTH|expected_findings", re.I)


def test_backend_never_references_truth():
    if not BACKEND.exists():
        import pytest
        pytest.skip("v2/backend not present in this worktree")
    hits = []
    for p in BACKEND.rglob("*"):
        if p.is_file() and p.suffix in (".py", ".json", ".toml", ".yaml", ".yml", ".md") and "tests" not in p.parts:
            if BAD.search(p.read_text(encoding="utf-8", errors="ignore")):
                hits.append(str(p))
    assert not hits, hits
