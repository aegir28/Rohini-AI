"""The pure parts of the launch scripts: switch and CORS checks, name checks (yes/no only), cost in rupees."""

import importlib.util
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).parents[2] / "scripts"


def load(name: str):  # type: ignore[no-untyped-def]
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{name}.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


preflight = load("preflight")
launch = load("launch_check")

GOOD = {
    "ADVISORAI_AI_PROVIDER": "openai",
    "ADVISORAI_DATA_MODE": "synthetic_only",
    "ADVISORAI_OPENAI_SYNTHETIC_ONLY": "true",
    "ADVISORAI_DOCS_ENABLED": "false",
    "ADVISORAI_ENVIRONMENT": "production",
}


def test_all_switches_pass_when_set_for_synthetic_luna() -> None:
    assert all(ok for _label, ok, _note in preflight.check_switches(GOOD))


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("ADVISORAI_AI_PROVIDER", "fake"),
        ("ADVISORAI_DATA_MODE", "real_data"),
        ("ADVISORAI_OPENAI_SYNTHETIC_ONLY", "false"),
        ("ADVISORAI_DOCS_ENABLED", "true"),
    ],
)
def test_a_wrong_switch_fails(name: str, value: str) -> None:
    results = preflight.check_switches({**GOOD, name: value})
    assert not all(ok for _label, ok, _note in results)


def test_cors_rules() -> None:
    assert all(ok for _l, ok in preflight.check_cors("https://app.example.com,https://www.example.com"))
    for bad in (
        "*",
        "https://app.example.com/",
        "http://app.example.com",
        "https://a.com,http://localhost:3000",
        "",
    ):
        assert not all(ok for _l, ok in preflight.check_cors(bad)), bad


def test_name_check_reports_yes_or_no_never_a_value() -> None:
    results = preflight.check_names(
        {"ADVISORAI_SUPABASE_URL": "https://secret.example", "ADVISORAI_DATABASE_URL": "  "}
    )
    assert (
        dict(results)["ADVISORAI_SUPABASE_URL"] is True and dict(results)["ADVISORAI_DATABASE_URL"] is False
    )
    assert all(isinstance(v, bool) for _n, v in results)


def test_the_luna_model_comes_from_the_registry_and_migrations_are_listed() -> None:
    assert preflight.luna_model() == "gpt-6-luna"
    versions = preflight.migration_versions()
    assert versions and versions == sorted(versions)


def test_cost_in_rupees_uses_the_stated_rate() -> None:
    assert launch.micro_usd_to_inr(1_200_000, 95) == pytest.approx(114.0)
    rows = [{"run_id": "a", "cost_micro_usd": 500}, {"run_id": "b", "cost_micro_usd": 700}]
    assert launch.run_cost_micro(rows, ["a", "zzz"]) == {"a": 500}
    assert launch.average([]) is None and launch.average([2.0, 4.0]) == 3.0


def test_gold_cases_are_found() -> None:
    assert len(launch.gold_cases(3)) == 3
