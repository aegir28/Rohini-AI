"""The fast YAML loader must give exactly what `yaml.safe_load` gives, refuse unsafe tags, and keep the same errors."""

from pathlib import Path

import pytest
import yaml

from app.core import yamlfast

REGISTRY = Path(__file__).resolve().parents[3] / "registry"
FILES = sorted(p for p in REGISTRY.rglob("*.yaml"))


def test_registry_files_found() -> None:
    assert len(FILES) >= 15


@pytest.mark.parametrize("path", FILES, ids=lambda p: str(p.relative_to(REGISTRY)))
def test_same_result_as_safe_load(path: Path) -> None:
    text = path.read_text(encoding="utf-8")
    assert yamlfast.safe_load(text) == yaml.safe_load(text)


def test_unsafe_python_tag_is_refused() -> None:
    with pytest.raises(yaml.YAMLError):
        yamlfast.safe_load("x: !!python/object/apply:os.system ['echo hi']")


def test_malformed_yaml_raises_yaml_error() -> None:
    with pytest.raises(yaml.YAMLError):
        yamlfast.safe_load("a: [1, 2\nb: : :")


def test_empty_document_is_none() -> None:
    assert yamlfast.safe_load("") is None
