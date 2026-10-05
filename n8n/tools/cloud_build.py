"""Builds n8n CLOUD variants of the five committed workflow files. The committed `n8n/workflows/*.json` are never
modified; the variants are written to `n8n/cloud-build/` (git-ignored).

n8n Cloud differs from the self-hosted setup in two ways this tool compensates for, and changes NOTHING else:

  1. `$env` is blocked in Cloud Code nodes, so `$env.ADVISORAI_*` becomes `$vars.ADVISORAI_*` (Cloud custom
     variables). The variables themselves are a deployment prerequisite you supply by hand; no value is read,
     written or printed here.
  2. Cloud assigns its own workflow ids on import, so every Execute Workflow reference (and the master's
     `errorWorkflow` setting) is rewritten from the repository id to the id Cloud assigned.

Workflows are imported leaves first, so ids are learned one import at a time. Run `build` again after each import
with every id learned so far; it writes the files whose references are all resolvable and lists the rest:

    python3 n8n/tools/cloud_build.py build --id signed=<cloud id>
    python3 n8n/tools/cloud_build.py build --id signed=<id> --id stage=<id> --id fanout=<id> --id error=<id>
    python3 n8n/tools/cloud_build.py verify --id signed=<id> ...      # re-checks what was written

Keys: master, signed, stage, fanout, error (the five logical workflows; the repository ids
advisorai-master ... are accepted as aliases). Ids are identifiers, not secrets. See docs/n8n-cloud.md.
"""

import argparse
import copy
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "workflows"
OUT = ROOT / "cloud-build"

# logical key -> (committed file, repository id)
FILES = {
    "master": ("advisorai-00-master.json", "advisorai-master"),
    "signed": ("advisorai-05-signed-call.json", "advisorai-signed-call"),
    "stage": ("advisorai-10-run-stage.json", "advisorai-run-stage"),
    "fanout": ("advisorai-20-fanout-stage.json", "advisorai-fanout-stage"),
    "error": ("advisorai-90-error-recovery.json", "advisorai-error-recovery"),
}
REPO_ID = {key: rid for key, (_f, rid) in FILES.items()}
KEY_OF = {rid: key for key, rid in REPO_ID.items()}
IMPORT_ORDER = ("signed", "stage", "fanout", "error", "master")  # leaves first
VARS_PREFIX = "ADVISORAI_"
CLOUD_ID = re.compile(r"^[A-Za-z0-9]{8,32}$")

# Shapes that must never be written to a generated file.
SECRET_SHAPES = {
    "provider key": re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
    "jwt": re.compile(r"eyJ[A-Za-z0-9_-]{20,}\."),
    "private key": re.compile(r"BEGIN [A-Z ]*PRIVATE KEY"),
    "long hex": re.compile(r"\b[0-9a-fA-F]{40,}\b"),
    "long base64": re.compile(r"[A-Za-z0-9+/=]{40,}"),
}


class CloudBuildError(Exception):
    pass


# ── ids ─────────────────────────────────────────────────────────────────────────────────────────────
def parse_id_map(pairs: dict[str, str]) -> dict[str, str]:
    """Logical key (or repository id) -> Cloud id. Rejects unknown keys, malformed ids, a repository id used as a
    Cloud id (that would be a no-op that looks like a mapping) and one id given to two workflows."""
    out: dict[str, str] = {}
    for raw_key, cloud_id in pairs.items():
        key = KEY_OF.get(raw_key, raw_key)
        if key not in FILES:
            raise CloudBuildError(f"unknown workflow key {raw_key!r}; expected one of {', '.join(FILES)}")
        if not CLOUD_ID.match(cloud_id):
            raise CloudBuildError(f"{key}: {cloud_id!r} does not look like an n8n Cloud workflow id")
        if cloud_id in REPO_ID.values():
            raise CloudBuildError(f"{key}: the repository id is not a Cloud id")
        out[key] = cloud_id
    ids = list(out.values())
    if len(set(ids)) != len(ids):
        raise CloudBuildError("two workflows were given the same Cloud id")
    return out


def _execute_workflow_nodes(flow: dict[str, Any]) -> list[dict[str, Any]]:
    return [n for n in flow["nodes"] if n.get("type") == "n8n-nodes-base.executeWorkflow"]


def references(flow: dict[str, Any]) -> set[str]:
    """Logical keys this workflow points at (Execute Workflow nodes and the errorWorkflow setting)."""
    refs = {KEY_OF[n["parameters"]["workflowId"]["value"]] for n in _execute_workflow_nodes(flow)}
    error = flow.get("settings", {}).get("errorWorkflow")
    if error:
        refs.add(KEY_OF[error])
    return refs


# ── the transform: the ONLY two kinds of change ──────────────────────────────────────────────────────
def _vars(text: str) -> str:
    return text.replace("$env." + VARS_PREFIX, "$vars." + VARS_PREFIX)


def _walk_strings(value: Any) -> Any:
    if isinstance(value, str):
        return _vars(value)
    if isinstance(value, list):
        return [_walk_strings(v) for v in value]
    if isinstance(value, dict):
        return {k: _walk_strings(v) for k, v in value.items()}
    return value


def transform(flow: dict[str, Any], ids: dict[str, str]) -> dict[str, Any]:
    """Returns the Cloud variant of one workflow. Raises when a reference has no Cloud id."""
    out = copy.deepcopy(flow)
    out["nodes"] = _walk_strings(out["nodes"])
    for node in _execute_workflow_nodes(out):
        key = KEY_OF[node["parameters"]["workflowId"]["value"]]
        if key not in ids:
            raise CloudBuildError(f"no Cloud id for {key}")
        node["parameters"]["workflowId"]["value"] = ids[key]
    error = out.get("settings", {}).get("errorWorkflow")
    if error:
        key = KEY_OF[error]
        if key not in ids:
            raise CloudBuildError(f"no Cloud id for {key}")
        out["settings"]["errorWorkflow"] = ids[key]
    return out


def load_sources() -> dict[str, dict[str, Any]]:
    return {key: json.loads((SOURCE / f).read_text(encoding="utf-8")) for key, (f, _r) in FILES.items()}


# ── verification ─────────────────────────────────────────────────────────────────────────────────────
def verify_flow(key: str, flow: dict[str, Any], ids: dict[str, str]) -> list[str]:
    """Problems with one generated file; empty when it is sound."""
    problems: list[str] = []
    raw = json.dumps(flow)
    if "$env" in raw:
        problems.append(f"{key}: a $env reference remains")
    cloud_ids = set(ids.values())
    for node in _execute_workflow_nodes(flow):
        ref = node["parameters"]["workflowId"]["value"]
        if ref not in cloud_ids:
            problems.append(f"{key}: Execute Workflow {node['name']!r} points at {ref!r}, not in the Cloud id map")
    error = flow.get("settings", {}).get("errorWorkflow")
    if error and error not in cloud_ids:
        problems.append(f"{key}: errorWorkflow {error!r} is not in the Cloud id map")
    problems += [f"{key}: {why} shaped literal" for why, pat in SECRET_SHAPES.items() if pat.search(raw)]
    return problems


def verify_dir(directory: Path, ids: dict[str, str]) -> list[str]:
    problems: list[str] = []
    found = 0
    for key, (filename, _r) in FILES.items():
        path = directory / filename
        if not path.exists():
            continue
        found += 1
        problems += verify_flow(key, json.loads(path.read_text(encoding="utf-8")), ids)
    if not found:
        problems.append(f"no generated workflow found in {directory}")
    return problems


# ── build ────────────────────────────────────────────────────────────────────────────────────────────
def build(ids: dict[str, str], out_dir: Path = OUT) -> tuple[list[str], dict[str, list[str]]]:
    """Writes every workflow whose references are all in `ids`. Returns (written, skipped -> missing keys)."""
    sources = load_sources()
    written: list[str] = []
    skipped: dict[str, list[str]] = {}
    out_dir.mkdir(parents=True, exist_ok=True)
    for key in IMPORT_ORDER:
        missing = sorted(references(sources[key]) - set(ids))
        if missing:
            skipped[key] = missing
            continue
        variant = transform(sources[key], ids)
        problems = verify_flow(key, variant, ids)
        if problems:
            raise CloudBuildError("; ".join(problems))
        (out_dir / FILES[key][0]).write_text(json.dumps(variant, indent=2) + "\n", encoding="utf-8")
        written.append(key)
    return written, skipped


def required_variables() -> list[str]:
    """Names (never values) of the Cloud variables the generated workflows read."""
    names: set[str] = set()
    for flow in load_sources().values():
        names |= set(re.findall(r"\$env\.(" + VARS_PREFIX + r"[A-Z0-9_]+)", json.dumps(flow)))
    return sorted(names)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("build", "verify", "variables"))
    parser.add_argument("--id", action="append", default=[], metavar="KEY=CLOUD_ID")
    args = parser.parse_args(argv)
    try:
        if args.command == "variables":
            print("\n".join(required_variables()))
            return 0
        pairs = dict(item.split("=", 1) for item in args.id)
        ids = parse_id_map(pairs)
        if args.command == "verify":
            problems = verify_dir(OUT, ids)
            print("\n".join(problems) if problems else f"ok: {OUT} verified")
            return 1 if problems else 0
        written, skipped = build(ids)
    except (CloudBuildError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    print(f"wrote to {OUT}: {', '.join(written) or 'nothing'}")
    for key, missing in skipped.items():
        print(f"not yet buildable: {key} (needs the Cloud id of: {', '.join(missing)})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
