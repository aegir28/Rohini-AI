"""The n8n Cloud build step: it rewrites workflow-id references (Execute Workflow nodes and `errorWorkflow`) and
nothing else. Variable access (`$vars` first, `$env` fallback) is already in the committed files. The committed files
are never touched."""

import copy
import hashlib
import importlib.util
import json
import re
from pathlib import Path
from typing import Any

import pytest

N8N = Path(__file__).resolve().parents[3] / "n8n"
spec = importlib.util.spec_from_file_location("cloud_build", N8N / "tools" / "cloud_build.py")
assert spec and spec.loader
cb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cb)

IDS = {
    "signed": "2gI9R00RYxNRFnD",
    "stage": "Ab3dEf6hIj9LmNo",
    "fanout": "Pq1sTu4vWx7YzAb",
    "error": "Cd2fGh5jKl8NpQr",
    "master": "St3vWx6zAb9DeFg",
}
SOURCES = cb.load_sources()


def _strip(flow: dict[str, Any]) -> dict[str, Any]:
    """The workflow with everything the transform is allowed to change neutralised."""
    out = copy.deepcopy(flow)
    for node in out["nodes"]:
        if node["type"] == "n8n-nodes-base.executeWorkflow":
            node["parameters"]["workflowId"]["value"] = "<ID>"
    if out["settings"].get("errorWorkflow"):
        out["settings"]["errorWorkflow"] = "<ID>"
    return out


def test_the_five_logical_keys_and_repository_ids_are_preserved() -> None:
    assert list(cb.FILES) == ["master", "signed", "stage", "fanout", "error"]
    assert cb.REPO_ID == {
        "master": "advisorai-master",
        "signed": "advisorai-signed-call",
        "stage": "advisorai-run-stage",
        "fanout": "advisorai-fanout-stage",
        "error": "advisorai-error-recovery",
    }
    for key, flow in SOURCES.items():
        assert flow["id"] == cb.REPO_ID[key]


@pytest.mark.parametrize("key", list(cb.FILES))
def test_the_transform_changes_only_workflow_ids(key: str) -> None:
    out = cb.transform(SOURCES[key], IDS)
    assert json.dumps(_strip(out), sort_keys=True) == json.dumps(_strip(SOURCES[key]), sort_keys=True)
    assert not re.search(r"\$env\.", json.dumps(out))  # variable access is untouched and already Cloud-safe
    # the graph is identical
    assert out["connections"] == SOURCES[key]["connections"]
    assert [n["name"] for n in out["nodes"]] == [n["name"] for n in SOURCES[key]["nodes"]]
    assert out["id"] == SOURCES[key]["id"]  # Cloud ignores it; the tool does not invent another change


def test_every_reference_is_rewritten_to_the_supplied_cloud_id() -> None:
    master = cb.transform(SOURCES["master"], IDS)
    refs = {n["parameters"]["workflowId"]["value"] for n in cb._execute_workflow_nodes(master)}
    assert refs == {IDS["signed"], IDS["stage"], IDS["fanout"]}
    assert master["settings"]["errorWorkflow"] == IDS["error"]
    fan = cb.transform(SOURCES["fanout"], IDS)
    assert {n["parameters"]["workflowId"]["value"] for n in cb._execute_workflow_nodes(fan)} == {
        IDS["signed"],
        IDS["stage"],
    }


def test_the_committed_workflow_files_are_not_modified_by_a_build(tmp_path: Path) -> None:
    before = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (N8N / "workflows").glob("*.json")}
    cb.build(IDS, tmp_path)
    after = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (N8N / "workflows").glob("*.json")}
    assert before == after and len(before) == 5


def test_build_writes_only_what_it_can_resolve_and_names_the_rest(tmp_path: Path) -> None:
    written, skipped = cb.build({"signed": IDS["signed"]}, tmp_path)
    assert sorted(written) == ["error", "signed", "stage"]  # these reference at most `signed`
    assert skipped == {"fanout": ["stage"], "master": ["error", "fanout", "stage"]}
    assert sorted(p.name for p in tmp_path.iterdir()) == sorted(cb.FILES[k][0] for k in written)


def test_a_full_map_builds_all_five_and_verifies(tmp_path: Path) -> None:
    written, skipped = cb.build(IDS, tmp_path)
    assert sorted(written) == sorted(cb.FILES) and not skipped
    assert cb.verify_dir(tmp_path, IDS) == []


def test_verification_catches_an_unresolved_execute_workflow_reference(tmp_path: Path) -> None:
    cb.build(IDS, tmp_path)
    wrong = {**IDS, "stage": "ZzZzZzZzZzZzZz1"}
    problems = cb.verify_dir(tmp_path, wrong)
    assert any("not in the Cloud id map" in p for p in problems)


def test_verification_catches_a_direct_env_access() -> None:
    flow = cb.transform(SOURCES["signed"], IDS)
    code = next(n for n in flow["nodes"] if "jsCode" in n["parameters"])
    code["parameters"]["jsCode"] += "\nconst x = $env.ADVISORAI_N8N_HMAC_SECRET;"
    assert any("$env" in p for p in cb.verify_flow("signed", flow, IDS))


def test_the_committed_files_already_pass_the_env_check() -> None:
    for key, flow in SOURCES.items():
        assert not any("$env" in p for p in cb.verify_flow(key, flow, {**IDS})), key


@pytest.mark.parametrize(
    "literal",
    [
        "sk-" + "a" * 30,
        "eyJ" + "a" * 30 + ".payload",
        "-----BEGIN " + "PRIVATE KEY-----",
        "a" * 40 + "0123456789",
        "QUJD" * 12,
    ],
)
def test_verification_catches_secret_shaped_literals(literal: str) -> None:
    flow = cb.transform(SOURCES["signed"], IDS)
    code = next(n for n in flow["nodes"] if "jsCode" in n["parameters"])
    code["parameters"]["jsCode"] += "\n// " + literal
    assert any("shaped literal" in p for p in cb.verify_flow("signed", flow, IDS))


def test_the_committed_and_generated_files_hold_no_secret_shape(tmp_path: Path) -> None:
    cb.build(IDS, tmp_path)
    for path in [*(N8N / "workflows").glob("*.json"), *tmp_path.glob("*.json")]:
        text = path.read_text(encoding="utf-8")
        for why, pattern in cb.SECRET_SHAPES.items():
            assert not pattern.search(text), (path.name, why)


@pytest.mark.parametrize(
    ("pairs", "message"),
    [
        ({"nonsense": "2gI9R00RYxNRFnD"}, "unknown workflow key"),
        ({"signed": "short"}, "does not look like"),
        ({"signed": "advisorai-signed-call"}, "does not look like|repository id"),
        ({"signed": "2gI9R00RYxNRFnD", "stage": "2gI9R00RYxNRFnD"}, "same Cloud id"),
    ],
)
def test_a_bad_id_map_is_refused(pairs: dict[str, str], message: str) -> None:
    with pytest.raises(cb.CloudBuildError, match=message):
        cb.parse_id_map(pairs)


def test_repository_ids_are_accepted_as_aliases_for_the_keys() -> None:
    assert cb.parse_id_map({"advisorai-signed-call": IDS["signed"]}) == {"signed": IDS["signed"]}


def test_the_required_variables_are_names_only() -> None:
    names = cb.required_variables()
    assert names == [
        "ADVISORAI_API_BASE_URL",
        "ADVISORAI_N8N_HMAC_SECRET",
        "ADVISORAI_N8N_MAX_CLOCK_SKEW_SECONDS",
    ]


def test_the_output_directory_is_git_ignored() -> None:
    ignore = (N8N.parent / ".gitignore").read_text(encoding="utf-8")
    assert "n8n/cloud-build/" in ignore
    assert cb.OUT == N8N / "cloud-build"


def test_the_cli_reports_and_never_prints_values(capsys: pytest.CaptureFixture[str], tmp_path: Path) -> None:
    assert cb.main(["variables"]) == 0
    out = capsys.readouterr().out
    assert "ADVISORAI_N8N_HMAC_SECRET" in out
    assert cb.main(["build", "--id", "signed=short"]) == 2
