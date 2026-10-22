"""Upload validation: size, real file type (magic bytes), content hash and page count.

This is document validation only. It does NOT read, OCR, classify or interpret what is in the file; that
is the later extraction phase. Nothing here talks to a network or an AI service, and none of the file's
content is logged: the result carries only technical facts and a fixed, person-safe note.

Why sniff the bytes: the browser-declared type (and the file name) are untrusted input. The storage bucket
only checks the declared Content-Type, so the backend checks the content itself.
"""

import asyncio
import hashlib
from dataclasses import dataclass
from io import BytesIO
from typing import Final, Literal

from pypdf import PdfReader

MAX_BYTES: Final = 20 * 1024 * 1024
MAX_PDF_PAGES: Final = 300

Mime = Literal["application/pdf", "image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"]
Verdict = Literal["ok", "rejected"]

_PNG: Final = b"\x89PNG\r\n\x1a\n"
_JPEG: Final = b"\xff\xd8\xff"
# ISO base media "ftyp" brands: HEIC (an HEVC still) and HEIF (the generic container). The bytes are not
# decoded here; the vision model reads them as they are.
_HEIC_BRANDS: Final = frozenset({b"heic", b"heix", b"hevc", b"hevx"})
_HEIF_BRANDS: Final = frozenset({b"mif1", b"msf1", b"heim", b"heis"})
_HEIF_FAMILY: Final = frozenset({"image/heic", "image/heif"})
MAX_IMAGE_SIDE: Final = 20000


@dataclass(frozen=True, slots=True)
class ValidationResult:
    verdict: Verdict
    size_bytes: int
    sha256: str | None
    mime_type: Mime | None
    pages: int | None
    # Fixed, person-safe text shown on the document card. Never derived from the file's content.
    note: str | None


def sniff_mime(head: bytes) -> Mime | None:
    """The real type from the first bytes, or None when it is not a PDF, JPEG or PNG."""
    if head.startswith(_PNG):
        return "image/png"
    if head.startswith(_JPEG):
        return "image/jpeg"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    if head[4:8] == b"ftyp":
        brand = head[8:12]
        if brand in _HEIC_BRANDS:
            return "image/heic"
        if brand in _HEIF_BRANDS:
            return "image/heif"
    # A PDF may have a few bytes of junk before the header; the spec allows the first 1024.
    if b"%PDF-" in head[:1024]:
        return "application/pdf"
    return None


def _count_pdf_pages(data: bytes) -> tuple[int | None, str | None]:
    """(pages, problem). A problem is a fixed message; the parser's own text is never forwarded."""
    try:
        reader = PdfReader(BytesIO(data))
        if reader.is_encrypted:
            return None, "This PDF is password protected. Please upload an unlocked copy."
        pages = len(reader.pages)
    # broad on purpose: any parser failure means "cannot open"; the person gets one fixed message
    except Exception:
        return None, "We could not open this PDF. It may be damaged. Please upload another copy."
    if pages < 1:
        return None, "This PDF has no pages."
    if pages > MAX_PDF_PAGES:
        return None, f"This PDF has more than {MAX_PDF_PAGES} pages. Please upload the relevant pages."
    return pages, None


def _image_problem(data: bytes, mime: str) -> str | None:
    """A fixed note when an image is evidently damaged (cut short, or an impossible header), else None.

    A structural check on a few header and trailer bytes, not a decode: it catches a truncated or corrupt file
    early with a plain message instead of failing later inside the analysis."""
    damaged = "We could not read this image. It may be damaged. Please upload another copy."
    if mime == "image/png":
        if data[12:16] != b"IHDR" or len(data) < 33:
            return damaged
        width, height = int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        if not (0 < width <= MAX_IMAGE_SIDE and 0 < height <= MAX_IMAGE_SIDE):
            return damaged
        if b"IEND" not in data[-64:]:
            return damaged
    elif mime == "image/jpeg":
        if len(data) < 125 or b"\xff\xd9" not in data[-4096:]:
            return damaged
    elif mime == "image/webp":
        if len(data) < 30 or int.from_bytes(data[4:8], "little") + 8 > len(data):
            return damaged
    elif mime in ("image/heic", "image/heif"):
        box = int.from_bytes(data[:4], "big")
        if box < 12 or box > min(len(data), 1024) or len(data) < 64:
            return damaged
    return None


def _reject(size: int, sha256: str | None, note: str) -> ValidationResult:
    return ValidationResult("rejected", size, sha256, None, None, note)


def _validate(data: bytes, declared: str) -> ValidationResult:
    size = len(data)
    if size == 0:
        return _reject(0, None, "This file is empty.")
    if size > MAX_BYTES:
        return _reject(size, None, "This file is larger than 20 MB.")
    digest = hashlib.sha256(data).hexdigest()
    actual = sniff_mime(data[:1024])
    if actual is None:
        return _reject(size, digest, "Only PDF files and JPG, PNG, WEBP, HEIC or HEIF images are supported.")
    # HEIC and HEIF are one container family: phones and browsers label the same file either way. The sniffed
    # type is the one stored, so the bytes are never relabelled.
    same_family = {actual, declared} <= _HEIF_FAMILY
    if actual != declared and not same_family:
        return _reject(size, digest, "The file does not match the type it was uploaded as.")
    if actual == "application/pdf":
        pages, problem = _count_pdf_pages(data)
        if problem is not None:
            return _reject(size, digest, problem)
        return ValidationResult("ok", size, digest, actual, pages, None)
    problem = _image_problem(data, actual)
    if problem is not None:
        return _reject(size, digest, problem)
    return ValidationResult("ok", size, digest, actual, 1, None)


async def validate_upload(data: bytes, declared_mime: str) -> ValidationResult:
    """Validate downloaded upload bytes. CPU-bound parsing runs off the event loop."""
    return await asyncio.to_thread(_validate, data, declared_mime)
