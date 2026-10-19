"""Which tesseract languages are used: English always, Hindi too when its data is installed."""

import contextlib
import subprocess
from collections.abc import Iterator

import pytest

from app.docintel import ocr


class _Proc:
    def __init__(self, out: str) -> None:
        self.stdout = out.encode()
        self.returncode = 0


@pytest.fixture(autouse=True)
def _fresh_cache() -> Iterator[None]:
    ocr.tesseract_languages.cache_clear()
    yield
    ocr.tesseract_languages.cache_clear()


def _fake(monkeypatch: pytest.MonkeyPatch, out: str) -> None:
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: _Proc(out))


def test_english_and_hindi_when_both_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake(monkeypatch, "List of available languages (3):\neng\nhin\nosd\n")
    assert ocr.tesseract_languages("tesseract") == "eng+hin"


def test_english_only_when_hindi_data_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    _fake(monkeypatch, "List of available languages (2):\neng\nosd\n")
    assert ocr.tesseract_languages("tesseract") == "eng"


def test_english_when_the_binary_cannot_be_run(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*a: object, **k: object) -> None:
        raise FileNotFoundError

    monkeypatch.setattr(subprocess, "run", boom)
    assert ocr.tesseract_languages("tesseract") == "eng"


def test_explicit_language_is_respected(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[list[str]] = []

    def run(cmd: list[str], **k: object) -> _Proc:
        seen.append(cmd)
        return _Proc("")

    monkeypatch.setattr(subprocess, "run", run)
    with contextlib.suppress(Exception):
        ocr.TesseractOcrEngine(language="eng")._run(b"x")
    assert seen and seen[0][seen[0].index("-l") + 1] == "eng"
