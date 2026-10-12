"""Fictional image uploads for tests: structurally valid bytes (they pass the upload checks) that contain no picture,
and the scripted vision-model answers that go with them. Nothing here is a real medical image or real patient data."""

import hashlib
import struct
import uuid
import zlib
from dataclasses import dataclass, field
from typing import Any

_PAD = b"synthetic-test-image-not-a-real-picture-"


def png(seed: int = 0, side: int = 8) -> bytes:
    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    row = b"\x00" + bytes((seed + i) % 256 for i in range(side * 3))
    raw = zlib.compress(row * side)
    header = struct.pack(">IIBBBBB", side, side, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header) + chunk(b"IDAT", raw) + chunk(b"IEND", b"")


def jpeg(seed: int = 0) -> bytes:
    body = _PAD + str(seed).encode() + b"-" * 80
    return b"\xff\xd8\xff\xe0\x00\x10JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00" + body + b"\xff\xd9"


def webp(seed: int = 0) -> bytes:
    body = b"VP8 " + struct.pack("<I", 40) + _PAD[:30] + str(seed).encode().ljust(10, b"0")
    return b"RIFF" + struct.pack("<I", len(body) + 4) + b"WEBP" + body


def heic(seed: int = 0, brand: bytes = b"heic") -> bytes:
    box = struct.pack(">I", 24) + b"ftyp" + brand + b"\x00\x00\x00\x00" + b"mif1heic"
    return box + _PAD + str(seed).encode() + b"-" * 20


def analysis(
    image_type: str = "wound",
    *,
    quality: str = "adequate",
    observations: tuple[tuple[str, str], ...] = (),
    limitations: tuple[str, ...] = ("The exact size cannot be judged from a photograph.",),
    quality_limits: tuple[str, ...] = (),
    classification: str = "high",
    transcribed_text: str | None = None,
    marks: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """What the vision model returns for one image (the `ImageAnalysisOutput` shape)."""
    out: dict[str, Any] = {
        "image_type": image_type,
        "classification_confidence": classification,
        "quality": {"rating": quality, "limitations": list(quality_limits)},
        "observations": [{"text": t, "confidence": c} for t, c in observations],
        "limitations": list(limitations),
    }
    if transcribed_text is not None:
        out["transcribed_text"] = transcribed_text
    if marks is not None:
        out["marks"] = marks
    return out


@dataclass
class ImageSpec:
    """One uploaded image and what the scripted vision model answers for it (`None`: an answer that is not valid)."""

    n: int
    mime: str
    data: bytes
    answer: dict[str, Any] | None
    doc_id: uuid.UUID = field(init=False)

    def __post_init__(self) -> None:
        self.doc_id = uuid.UUID(f"6666666{self.n}-6666-4666-8666-666666666666")

    @property
    def sha(self) -> str:
        return hashlib.sha256(self.data).hexdigest()

    def ref(self, k: int) -> str:
        """The id of this image's k-th observation fact (1-based), as the pipeline names it."""
        return f"f_{str(self.doc_id)[:8]}_{k}"


def spec(n: int, kind: str = "png", answer: dict[str, Any] | None = None) -> ImageSpec:
    maker = {"png": (png, "image/png"), "jpeg": (jpeg, "image/jpeg"), "webp": (webp, "image/webp")}
    if kind in maker:
        make, mime = maker[kind]
        return ImageSpec(n, mime, make(n), answer)
    brand = b"heic" if kind == "heic" else b"mif1"
    return ImageSpec(n, f"image/{kind}", heic(n, brand), answer)
