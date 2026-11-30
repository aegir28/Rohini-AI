"""Upload safety (threat T3). Type by MAGIC BYTES (pdf/png/jpg only), size/page/pixel limits, no encrypted /
JavaScript / embedded-file / launch PDFs, parsing under a timeout, synthetic marker required, safe filenames.
Errors map to API error codes: unsupported_type, file_too_large, unsafe_file, not_synthetic."""
from __future__ import annotations

import concurrent.futures
import io
import re
import unicodedata
from dataclasses import dataclass

from . import synthetic

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 30
MAX_FILES_PER_CASE = 15
MAX_PIXELS = 40_000_000           # decompression-bomb guard for images
MAX_PAGE_POINTS = 5000 * 5000     # MediaBox area (pt^2) guard before rendering
PARSE_TIMEOUT_S = 10.0
_BAD_NAMES = {"/JS", "/JavaScript", "/EmbeddedFile", "/EmbeddedFiles", "/Launch", "/RichMedia", "/XFA", "/ImportData",
              "/SubmitForm", "/URI", "/GoToR", "/GoToE"}
_RAW_BAD = re.compile(rb"/(JavaScript|JS|EmbeddedFiles?|Launch|RichMedia|XFA|ImportData|URI|GoToR|GoToE)(?![A-Za-z0-9])")


class UploadError(Exception):
    def __init__(self, code: str, reason: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.reason = reason


@dataclass
class UploadInfo:
    kind: str       # pdf | png | jpg
    mime: str
    pages: int
    safe_name: str


MIME = {"pdf": "application/pdf", "png": "image/png", "jpg": "image/jpeg"}


def sniff(data: bytes) -> str | None:
    if data[:5] == b"%PDF-":
        return "pdf"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if data[:3] == b"\xff\xd8\xff":
        return "jpg"
    return None


def safe_filename(name: str | None) -> str:
    n = unicodedata.normalize("NFKC", (name or "")).replace("\\", "/").split("/")[-1]
    n = re.sub(r"[^A-Za-z0-9._ -]", "_", n).strip(" .")
    n = re.sub(r"\.{2,}", ".", n)
    return (n[:80] or "document")


def _walk_pdf(obj, seen: set, budget: list[int], depth: int = 0) -> bool:
    """True if the object graph contains a forbidden active/embedded feature."""
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject
    if budget[0] <= 0 or depth > 40:
        raise UploadError("unsafe_file", "pdf too complex")
    budget[0] -= 1
    if isinstance(obj, IndirectObject):
        key = (obj.idnum, obj.generation)
        if key in seen:
            return False
        seen.add(key)
        return _walk_pdf(obj.get_object(), seen, budget, depth + 1)
    if isinstance(obj, DictionaryObject):
        for k, v in obj.items():
            if k in _BAD_NAMES:
                return True
            if k in ("/S", "/Type", "/Subtype") and str(v) in _BAD_NAMES:
                return True
            if k == "/Parent":
                continue
            if _walk_pdf(v, seen, budget, depth + 1):
                return True
    elif isinstance(obj, ArrayObject):
        for v in obj:
            if _walk_pdf(v, seen, budget, depth + 1):
                return True
    return False


def _check_pdf(data: bytes) -> int:
    from pypdf import PdfReader
    if _RAW_BAD.search(data):
        raise UploadError("unsafe_file", "active or embedded content")
    try:
        r = PdfReader(io.BytesIO(data), strict=False)
    except Exception:
        raise UploadError("unsafe_file", "unreadable pdf") from None
    if r.is_encrypted:
        raise UploadError("unsafe_file", "encrypted pdf")
    try:
        n = len(r.pages)
    except Exception:
        raise UploadError("unsafe_file", "unreadable pdf") from None
    if n < 1:
        raise UploadError("unsafe_file", "no pages")
    if n > MAX_PAGES:
        raise UploadError("file_too_large", "too many pages")
    for p in r.pages:
        try:
            w, h = float(p.mediabox.width), float(p.mediabox.height)
        except Exception:
            raise UploadError("unsafe_file", "bad page size") from None
        if w <= 0 or h <= 0 or w * h > MAX_PAGE_POINTS:
            raise UploadError("unsafe_file", "page size out of range")
    if _walk_pdf(r.trailer, set(), [50000]):
        raise UploadError("unsafe_file", "active or embedded content")
    if not synthetic.pdf_has_marker(data):
        raise UploadError("not_synthetic")
    return n


def _trailing_bytes(data: bytes, kind: str) -> bool:
    """True if anything follows the PNG IEND chunk / the last JPEG EOI marker (polyglot / smuggled data)."""
    if kind == "png":
        i = data.rfind(b"IEND")
        return i < 0 or len(data) > i + 8
    i = data.rfind(b"\xff\xd9")
    return i < 0 or bool(data[i + 2:].strip(b"\x00\r\n "))


def _check_image(data: bytes, kind: str) -> int:
    from PIL import Image
    try:
        im = Image.open(io.BytesIO(data))
        fmt = (im.format or "").upper()
        if (kind == "png" and fmt != "PNG") or (kind == "jpg" and fmt != "JPEG"):
            raise UploadError("unsafe_file", "format mismatch")
        w, h = im.size
        if w <= 0 or h <= 0 or w * h > MAX_PIXELS:
            raise UploadError("unsafe_file", "image too large in pixels")
        im.verify()
    except UploadError:
        raise
    except Exception:       # includes DecompressionBombError
        raise UploadError("unsafe_file", "unreadable image") from None
    if not synthetic.image_has_marker(data):
        raise UploadError("not_synthetic")
    if _trailing_bytes(data, kind):
        raise UploadError("unsafe_file", "data after the end of the image (polyglot)")
    return 1


def validate_upload(name: str | None, data: bytes, *, timeout_s: float = PARSE_TIMEOUT_S) -> UploadInfo:
    if len(data) > MAX_BYTES:
        raise UploadError("file_too_large", "over 10 MB")
    if not data:
        raise UploadError("unsupported_type", "empty file")
    kind = sniff(data)
    if kind is None:
        raise UploadError("unsupported_type", "only pdf, png, jpg")
    fn = _check_pdf if kind == "pdf" else (lambda d: _check_image(d, kind))
    ex = concurrent.futures.ThreadPoolExecutor(max_workers=1)
    fut = ex.submit(fn, data)
    try:
        pages = fut.result(timeout=timeout_s)
    except concurrent.futures.TimeoutError:
        raise UploadError("unsafe_file", "parse timeout") from None
    finally:
        ex.shutdown(wait=False, cancel_futures=True)
    return UploadInfo(kind=kind, mime=MIME[kind], pages=pages, safe_name=safe_filename(name))
