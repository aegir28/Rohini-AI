"""OCR behind a replaceable interface.

`OcrEngine` reads one image (or one page of a document) and says how sure it is. `OcrTextExtractor` wraps a
`TextExtractor` and asks the engine only for pages that have no text layer; what comes back is kept only when
the engine's confidence clears a floor, otherwise the page stays unreadable and the pipeline reports the
information as missing instead of acting on a guess.

* `UnavailableOcrEngine` is the default: it reads nothing, so behaviour without a real engine is unchanged.
* `FixtureOcrEngine` is deterministic (text keyed by the SHA-256 of the file) for tests and demos.
* `TesseractOcrEngine` runs the local `tesseract` binary when it is installed (images only; it does not read
  PDFs). No network, no AI provider.

Recognised text is the content of a medical record: returned to the caller, never logged.
"""

import asyncio
import hashlib
import shutil
import subprocess
from dataclasses import dataclass
from typing import Protocol

from app.docintel.contracts import DocumentText, PageText, TextExtractor
from app.docintel.extract import ExtractionError

DEFAULT_MIN_CONFIDENCE = 0.6


@dataclass(frozen=True)
class OcrResult:
    text: str
    confidence: float  # 0..1; 0 when nothing was read
    # False: this engine cannot read this input at all here (not installed, wrong file type). Different from
    # `text == ""` with available=True, which means it looked and found nothing.
    available: bool = True


class OcrEngine(Protocol):
    name: str

    async def recognize(self, data: bytes, mime_type: str, page: int) -> OcrResult: ...


class UnavailableOcrEngine:
    name = "ocr-unavailable"

    async def recognize(self, data: bytes, mime_type: str, page: int) -> OcrResult:
        del data, mime_type, page
        return OcrResult(text="", confidence=0.0, available=False)


class FixtureOcrEngine:
    """Serves fixed results keyed by the SHA-256 of the file (hex), for tests and demos."""

    name = "ocr-fixture"

    def __init__(self, results: dict[str, OcrResult]) -> None:
        self._results = results

    async def recognize(self, data: bytes, mime_type: str, page: int) -> OcrResult:
        del mime_type, page
        return self._results.get(hashlib.sha256(data).hexdigest(), OcrResult(text="", confidence=0.0))


class TesseractOcrEngine:
    """The local `tesseract` CLI, images only. `available()` says whether the binary is on the PATH."""

    name = "tesseract"

    def __init__(
        self, binary: str = "tesseract", language: str = "eng", timeout_seconds: float = 60.0
    ) -> None:
        self._binary, self._lang, self._timeout = binary, language, timeout_seconds

    def available(self) -> bool:
        return shutil.which(self._binary) is not None

    def _run(self, data: bytes) -> OcrResult:
        # TSV output carries a per-word confidence (0-100, -1 for non-words).
        proc = subprocess.run(
            [self._binary, "stdin", "stdout", "-l", self._lang, "tsv"],
            input=data,
            capture_output=True,
            timeout=self._timeout,
            check=False,
        )
        if proc.returncode != 0:
            raise ExtractionError("ocr_failed")
        return parse_tesseract_tsv(proc.stdout.decode("utf-8", errors="replace"))

    async def recognize(self, data: bytes, mime_type: str, page: int) -> OcrResult:
        del page
        if mime_type not in ("image/png", "image/jpeg") or not self.available():
            return OcrResult(text="", confidence=0.0, available=False)  # never a silent "nothing found"
        try:
            return await asyncio.to_thread(self._run, data)
        except subprocess.TimeoutExpired as exc:
            raise ExtractionError("ocr_timeout") from exc


def parse_tesseract_tsv(tsv: str) -> OcrResult:
    """Words in reading order and the mean confidence of the real words (0..1)."""
    lines: dict[tuple[str, str, str, str], list[str]] = {}
    scores: list[float] = []
    for row in tsv.splitlines()[1:]:
        cols = row.split("\t")
        if len(cols) < 12 or not cols[11].strip():
            continue
        try:
            conf = float(cols[10])
        except ValueError:
            continue
        if conf < 0:
            continue
        lines.setdefault((cols[1], cols[2], cols[3], cols[4]), []).append(cols[11].strip())
        scores.append(conf / 100)
    if not scores:
        return OcrResult(text="", confidence=0.0)
    return OcrResult(
        text="\n".join(" ".join(words) for words in lines.values()), confidence=sum(scores) / len(scores)
    )


class OcrTextExtractor:
    """Adds OCR for the pages the wrapped extractor could not read; pages that have text are untouched."""

    def __init__(
        self, inner: TextExtractor, engine: OcrEngine, min_confidence: float = DEFAULT_MIN_CONFIDENCE
    ) -> None:
        if not 0 <= min_confidence <= 1:
            raise ValueError("min_confidence must be between 0 and 1")
        self._inner, self._engine, self._min = inner, engine, min_confidence

    async def extract(self, data: bytes, mime_type: str, doc_id: str) -> DocumentText:
        base = await self._inner.extract(data, mime_type, doc_id)
        if all(p.has_text_layer for p in base.pages):
            return base
        pages: list[PageText] = []
        used = False
        for p in base.pages:
            if p.has_text_layer:
                pages.append(p)
                continue
            try:
                result = await self._engine.recognize(data, mime_type, p.page)
            except ExtractionError:
                pages.append(p.model_copy(update={"ocr_status": "failed"}))
                continue
            used = True
            text = result.text.strip()
            if not result.available:
                pages.append(p.model_copy(update={"ocr_status": "unavailable"}))
            elif not text:
                pages.append(PageText(page=p.page, text="", has_text_layer=False, ocr_status="empty"))
            elif result.confidence >= self._min:
                pages.append(
                    PageText(
                        page=p.page,
                        text=text,
                        has_text_layer=True,
                        ocr_confidence=result.confidence,
                        ocr_status="read",
                    )
                )
            else:
                # Not confident enough to rely on: the page stays unreadable (reported, never guessed).
                pages.append(
                    PageText(
                        page=p.page,
                        text="",
                        has_text_layer=False,
                        ocr_confidence=result.confidence,
                        ocr_status="low_confidence",
                    )
                )
        extractor = f"{base.extractor}+{self._engine.name}" if used else base.extractor
        return DocumentText(doc_id=base.doc_id, pages=pages, extractor=extractor)


def build_text_extractor(engine: str, min_confidence: float = DEFAULT_MIN_CONFIDENCE) -> TextExtractor:
    """The configured extractor. The OCR path is ALWAYS present, so an image is never an empty success:

    * `tesseract`  the local binary is required (startup fails if it is missing: the deployed setting);
    * `auto`       tesseract when it is installed, otherwise the explicit "unavailable" engine;
    * `none`       the explicit "unavailable" engine: images are reported unreadable (`ocr_unavailable`).
    """
    from app.docintel.extract import PypdfTextExtractor

    base = PypdfTextExtractor()
    tesseract = TesseractOcrEngine()
    chosen: OcrEngine
    if engine == "tesseract":
        if not tesseract.available():
            raise RuntimeError("ocr_engine_unavailable: the tesseract binary is not on the PATH")
        chosen = tesseract
    elif engine == "auto":
        chosen = tesseract if tesseract.available() else UnavailableOcrEngine()
    elif engine == "none":
        chosen = UnavailableOcrEngine()
    else:
        raise ValueError(f"unknown ocr engine {engine!r}")
    return OcrTextExtractor(base, chosen, min_confidence)
