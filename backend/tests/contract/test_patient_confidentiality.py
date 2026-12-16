"""Confidentiality contract: the PATIENT surface never reveals how an analysis was made.

Walks the OpenAPI document of the real app. Every operation that is not operator-only (`x-audience: operator`, or under
/admin) must have response schemas whose property names, enum values and descriptions carry no specialist / agent /
routing / run-stage / reviewer / disagreement / model / provider / prompt vocabulary (app/safety/patient_surface.py).
Also scanned: the person-facing error messages and log formats of the patient modules, and the fixed chat labels.

A failure here means a patient-facing schema grew a field that names the machinery: move the field behind the operator
gate (app/api/operator.py) or rename it, never loosen the vocabulary."""

import ast
import re
from pathlib import Path
from typing import Any

import pytest

from app.api import patient_report as patient_report_module
from app.api import progress as progress_module
from app.chat import text as chat_text
from app.core.config import Settings
from app.main import create_app
from app.safety.patient_surface import key_leaks, text_leaks

APP = Path(__file__).resolve().parents[2] / "app"
SKIP_PREFIXES = ("/api/v1/admin",)


@pytest.fixture(scope="module")
def spec() -> dict[str, Any]:
    app = create_app(Settings(environment="test", _env_file=None))
    return app.openapi()


def _resolve(spec: dict[str, Any], node: Any, seen: frozenset[str] = frozenset()) -> list[tuple[str, str]]:
    """(kind, value) pairs reachable from a schema node: property names, enum values, const values."""
    out: list[tuple[str, str]] = []
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str):
            name = ref.rsplit("/", 1)[-1]
            if name in seen:
                return out
            return _resolve(spec, spec["components"]["schemas"][name], seen | {name})
        for key, value in node.items():
            if key == "properties" and isinstance(value, dict):
                for prop, sub in value.items():
                    out.append(("property", prop))
                    out.extend(_resolve(spec, sub, seen))
            elif key == "enum" and isinstance(value, list):
                out.extend(("enum", str(v)) for v in value if isinstance(v, str))
            elif key == "const" and isinstance(value, str):
                out.append(("enum", value))
            elif key == "description" and isinstance(value, str):
                out.append(("description", value))
            elif isinstance(value, (dict, list)):
                out.extend(_resolve(spec, value, seen))
    elif isinstance(node, list):
        for item in node:
            out.extend(_resolve(spec, item, seen))
    return out


def patient_operations(spec: dict[str, Any]) -> list[tuple[str, str, dict[str, Any]]]:
    ops = []
    for path, item in spec["paths"].items():
        if path.startswith(SKIP_PREFIXES):
            continue
        for method, op in item.items():
            if method not in ("get", "post", "put", "patch", "delete"):
                continue
            if op.get("x-audience") == "operator":
                continue
            ops.append((path, method, op))
    return ops


def test_the_patient_surface_exists_and_the_internal_views_are_marked_operator(spec: dict[str, Any]) -> None:
    operator = {
        (path, method)
        for path, item in spec["paths"].items()
        for method, op in item.items()
        if isinstance(op, dict) and op.get("x-audience") == "operator"
    }
    assert len(patient_operations(spec)) > 40
    # the views that show how an analysis was made are all behind the operator gate
    for needle in (
        "/results/perspectives",
        "/results/cross-review",
        "/results/synthesis",
        "/results/trace/",
        "/results/report",
        "/results/evidence",
        "/results/case-report",
        "/runs/{run_id}/perspectives",
    ):
        assert any(needle in path for path, _ in operator), needle
    assert ("/api/v1/analysis/{run_id}", "get") in operator
    # and the new patient views are not
    patient = {(p, m) for p, m, _ in patient_operations(spec)}
    for route in (
        ("/api/v1/cases/{case_id}/progress", "get"),
        ("/api/v1/cases/{case_id}/report", "get"),
        ("/api/v1/consent/status", "get"),
        ("/api/v1/consent", "post"),
        ("/api/v1/onboarding/tutorial", "get"),
        ("/api/v1/onboarding/tutorial", "post"),
    ):
        assert route in patient, route


def test_no_patient_response_schema_names_the_machinery(spec: dict[str, Any]) -> None:
    problems: list[str] = []
    for path, method, op in patient_operations(spec):
        for status, response in op.get("responses", {}).items():
            for media in response.get("content", {}).values():
                for kind, value in _resolve(spec, media.get("schema", {})):
                    bad = text_leaks(value) if kind == "description" else key_leaks(value)
                    if bad:
                        problems.append(f"{method.upper()} {path} [{status}] {kind}: {value!r}")
    assert not problems, "patient schemas name internals:\n" + "\n".join(sorted(set(problems)))


def test_operation_texts_of_patient_routes_carry_no_internal_words(spec: dict[str, Any]) -> None:
    problems = [
        f"{method.upper()} {path}: {text!r}"
        for path, method, op in patient_operations(spec)
        for text in (op.get("summary", ""), op.get("description", ""))
        if text and text_leaks(text)
    ]
    assert not problems, "\n".join(problems)


def test_the_new_progress_and_report_schemas_are_exactly_the_contract(spec: dict[str, Any]) -> None:
    schemas = spec["components"]["schemas"]
    assert set(schemas["CaseProgress"]["properties"]) == {
        "state",
        "stage_code",
        "step",
        "total_steps",
        "percent_from_events",
        "events",
        "failure_message",
    }
    assert set(schemas["ProgressEvent"]["properties"]) == {"seq", "stage_code", "at"}
    assert set(
        schemas["StageCode"]["enum"]
        if "StageCode" in schemas
        else schemas["ProgressEvent"]["properties"]["stage_code"]["enum"]
    ) == {"received", "history", "review", "connect", "prepare", "ready", "failed"}
    assert set(schemas["PatientReportView"]["properties"]) == {
        "snapshot_id",
        "version",
        "case_id",
        "generated_at",
        "summary",
        "questions_current_doctor",
        "questions_second_opinion",
        "partial",
        # a fixed level only (`emergency` | `today`): the client shows its own fixed words for each
        "urgency",
    }
    assert schemas["PatientReportView"]["properties"]["urgency"]["enum"] == ["emergency", "today"]


def test_the_failure_message_is_fixed_generic_text_in_every_language() -> None:
    assert set(chat_text.ANALYSIS_FAILED) == {"en", "hi", "hinglish"}
    assert chat_text.ANALYSIS_FAILED["en"] == (
        "We couldn't finish your report this time. Your information is saved and your report credit has "
        "been returned. You can try again."
    )
    assert not [t for t in chat_text.ANALYSIS_FAILED.values() if text_leaks(t)]


def test_the_walker_really_finds_leaks_on_the_operator_views(spec: dict[str, Any]) -> None:
    """Guards the guard: the same walk over an operator-only view DOES report internal vocabulary."""
    op = spec["paths"]["/api/v1/cases/{case_id}/results/perspectives"]["get"]
    found = [
        value
        for response in op["responses"].values()
        for media in response.get("content", {}).values()
        for kind, value in _resolve(spec, media.get("schema", {}))
        if kind == "property" and key_leaks(value)
    ]
    assert found, "the walker found nothing on a view that is full of specialist data"


def _strings(call: ast.Call) -> list[str]:
    out = []
    for arg in call.args:
        for node in ast.walk(arg):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                out.append(node.value)
    return out


def _app_error_messages(path: Path) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
            if name == "AppError" and len(node.args) >= 2:
                for sub in ast.walk(node.args[1]):
                    if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                        found.append((node.lineno, sub.value))
    return found


def _log_formats(path: Path) -> list[tuple[int, str]]:
    found: list[tuple[int, str]] = []
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr in ("debug", "info", "warning", "error", "exception")
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "logger"
        ):
            found.extend((node.lineno, s) for s in _strings(node)[:1])
    return found


# Modules whose responses, errors and logs reach the PATIENT (not the operator-only views, the pipeline or admin).
PATIENT_MODULES = [
    "api/cases.py",
    "api/consent.py",
    "api/people.py",
    "api/documents.py",
    "api/chat.py",
    "api/progress.py",
    "api/patient_report.py",
    "api/credits.py",
    "api/me.py",
    "api/evidence.py",
    "api/data_rights.py",
    "api/push.py",
    "api/second_opinion.py",
    "services/cases.py",
    "services/consent.py",
    "services/people.py",
    "services/documents.py",
    "chat/service.py",
    "orchestration/starter.py",
]


@pytest.mark.parametrize("module", PATIENT_MODULES)
def test_patient_error_messages_and_logs_name_no_internals(module: str) -> None:
    path = APP / module
    bad = [f"{module}:{n}: {s!r}" for n, s in _app_error_messages(path) if text_leaks(s)]
    bad += [f"{module}:{n} (log): {s!r}" for n, s in _log_formats(path) if text_leaks(s)]
    assert not bad, "\n".join(bad)


def test_the_fixed_chat_words_name_no_internals() -> None:
    values: list[str] = []
    for name in dir(chat_text):
        attr = getattr(chat_text, name)
        if isinstance(attr, dict):
            for v in attr.values():
                if isinstance(v, str):
                    values.append(v)
                elif isinstance(v, dict):
                    values.extend(x for x in v.values() if isinstance(x, str))
        elif isinstance(attr, str) and not name.startswith("_"):
            values.append(attr)
    bad = [v for v in values if text_leaks(v)]
    assert not bad, bad


def test_the_vocabulary_catches_what_it_should_and_not_everyday_words() -> None:
    for leak in (
        "specialist_reports",
        "perspectives",
        "routing",
        "cross_review",
        "model_id",
        "provider",
        "prompt_version",
        "run_stages",
        "reviewer_notes",
        "disagreement",
        "agent_count",
        "interim_doctor",
    ):
        assert key_leaks(leak), leak
    for fine in (
        "stage_code",
        "total_steps",
        "step",
        "percent_from_events",
        "summary",
        "questions_current_doctor",
        "snapshot_id",
        "accepted_version",
        "state",
    ):
        assert not key_leaks(fine), fine
    for leak in (
        "A specialist panel agreed.",
        "The routing chose three agents.",
        "Run by GPT-6.",
        "OpenAI said so",
    ):
        assert text_leaks(leak), leak
    for fine in (
        "Please see a specialist for this.",
        "Seek prompt medical attention.",
        "From a different perspective, rest.",
    ):
        assert not text_leaks(fine), fine


def test_the_progress_module_documents_the_generic_codes_only() -> None:
    source = Path(progress_module.__file__).read_text(encoding="utf-8")
    assert re.search(r"received", source) and "specialist_fanout" not in source
    assert "document_text" not in Path(patient_report_module.__file__).read_text(encoding="utf-8")
