"""Safety net for a Pillow major upgrade: the four image modules (conversion, quality, repair, evidence) are pinned to
what they do today, so a change in Pillow's behaviour fails here and not in front of a patient.

Everything is drawn by code or comes from the synthetic fixture; no network, no real document.

* golden numbers: recorded under Pillow 12.3 and compared with a small tolerance (resampling and filters are the
  parts a major release is most likely to nudge);
* deprecations: the pipeline is run with DeprecationWarning turned into an error, so a call Pillow is about to
  remove fails loudly;
* hostile and odd input: pixel bombs, truncated files, other modes and formats must be refused or handled, never crash.
"""

import io
import struct
import warnings
import zlib
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFilter

from app.ai.image_convert import for_vision_api
from app.ai.types import ProviderRejectedError
from app.casemodel import imagequality
from app.docintel import imagerepair
from app.docintel.evidence_stage import build_bundle_sync

HEIC = (Path(__file__).parent.parent / "fixtures/images/real_hevc_96x96.heic").read_bytes()


def _page(width: int = 1400, height: int = 1800) -> Image.Image:
    img = Image.new("RGB", (width, height), "white")
    d = ImageDraw.Draw(img)
    for i in range(28):
        y = 60 + i * 60
        d.rectangle((80, y, 80 + 900 - (i % 5) * 90, y + 22), fill="black")
    return img


def _bytes(img: Image.Image, fmt: str = "PNG", **kw: object) -> bytes:
    out = io.BytesIO()
    img.save(out, fmt, **kw)
    return out.getvalue()


def _png_header_only(width: int, height: int) -> bytes:
    """A PNG whose header declares a huge size but which carries almost no data (a decompression bomb)."""

    def chunk(kind: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)  # 8-bit greyscale
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(b"\x00" * 16))
        + chunk(b"IEND", b"")
    )


def _heic(img: Image.Image, **kw: object) -> bytes:
    from pillow_heif import register_heif_opener

    register_heif_opener()
    return _bytes(img, "HEIF", **kw)


# ── golden numbers (recorded under Pillow 12.3.0) ──────────────────────────────────────────────────────────────────

CASES = {
    # name: (builder, issues, severe, sharpness, brightness, tilt, repairs, repaired size)
    "clean": (lambda: _page(), [], [], 0.00837, 207.4, 0.0, [], (1400, 1800)),
    "blur": (
        lambda: _page().filter(ImageFilter.GaussianBlur(9)),
        ["blur"],
        ["blur"],
        0.00002,
        207.4,
        0.0,
        ["sharpened"],
        (1400, 1800),
    ),
    "dark": (
        lambda: Image.eval(_page(), lambda v: v // 6),
        ["dark"],
        ["dark"],
        0.00967,
        34.2,
        0.0,
        ["brightened", "contrast", "denoised"],
        (1400, 1800),
    ),
    "tilt": (
        lambda: _page().rotate(6, expand=True, fillcolor="white"),
        [],
        [],
        0.01024,
        215.9,
        6.0,
        ["deskewed"],
        (1776, 2094),
    ),
    "huge": (
        lambda: _page(5200, 6700),
        [],
        [],
        0.02315,
        251.6,
        0.0,
        ["downscaled", "contrast"],
        (1707, 2200),
    ),
    "small": (lambda: _page(500, 650), [], [], 0.0162, 179.2, 0.0, ["upscaled", "denoised"], (900, 1170)),
}


@pytest.mark.parametrize("name", list(CASES))
def test_quality_numbers_have_not_moved(name: str) -> None:
    build, issues, severe, sharp, bright, tilt, _, _ = CASES[name]
    q = imagequality.assess(_bytes(build()))   # type: ignore[no-untyped-call]
    assert q.judged and q.issues == issues and q.severe == severe
    assert q.metrics["sharpness"] == pytest.approx(sharp, abs=max(0.0005, sharp * 0.1))
    assert q.metrics["brightness"] == pytest.approx(bright, abs=1.5)
    assert q.metrics["tilt_degrees"] == pytest.approx(tilt, abs=0.6)


@pytest.mark.parametrize("name", list(CASES))
def test_repair_choices_and_sizes_have_not_moved(name: str) -> None:
    build, *_, repairs, size = CASES[name]
    r = imagerepair.repair(_bytes(build()))   # type: ignore[no-untyped-call]
    assert r is not None and r.repairs == repairs
    assert abs(r.width - size[0]) <= 3 and abs(r.height - size[1]) <= 3
    with Image.open(io.BytesIO(r.data)) as out:
        assert out.size == (r.width, r.height)


def test_repair_makes_the_dark_page_as_bright_as_a_good_one() -> None:
    r = imagerepair.repair(_bytes(CASES["dark"][0]()))   # type: ignore[no-untyped-call]
    assert r is not None and r.after["brightness"] == pytest.approx(207.4, abs=3) and r.after["severe"] == 0.0


# ── deprecations: a call Pillow is about to remove must fail here ───────────────────────────────────────────────────


def test_the_whole_image_pipeline_raises_no_deprecation_warning() -> None:
    with warnings.catch_warnings():
        warnings.simplefilter("error", DeprecationWarning)
        warnings.simplefilter("error", PendingDeprecationWarning)
        for build, *_ in CASES.values():
            data = _bytes(build())   # type: ignore[no-untyped-call]
            imagequality.assess(data)
            imagerepair.repair(data)
            build_bundle_sync("d1", data, ocr=None)
        for_vision_api("image/heic", HEIC)


# ── conversion: HEIC in, a plain JPEG out ───────────────────────────────────────────────────────────────────────────


@pytest.mark.parametrize("mode", ["RGB", "RGBA", "L"])
def test_heic_of_other_colour_modes_becomes_an_rgb_jpeg(mode: str) -> None:
    src = Image.new(mode, (64, 48), 128 if mode == "L" else (200, 30, 30, 255)[: len(mode)])
    mime, out = for_vision_api("image/heic", _heic(src))
    assert mime == "image/jpeg"
    with Image.open(io.BytesIO(out)) as img:
        assert img.format == "JPEG" and img.mode == "RGB" and img.size == (64, 48)


def test_heic_exif_orientation_is_applied_and_metadata_is_dropped() -> None:
    src = Image.new("RGB", (80, 40), "white")
    exif = Image.Exif()
    exif[0x0112] = 6  # rotate 90 degrees clockwise to display
    exif[0x010F] = "SomeCameraMaker"
    _, out = for_vision_api("image/heic", _heic(src, exif=exif.tobytes()))
    with Image.open(io.BytesIO(out)) as img:
        assert img.size == (40, 80)  # turned upright
        assert len(img.getexif()) == 0  # no location, device or time survives
        assert b"SomeCameraMaker" not in out


def test_a_truncated_heic_is_refused_not_crashed() -> None:
    with pytest.raises(ProviderRejectedError):
        for_vision_api("image/heic", HEIC[: len(HEIC) // 2])


# ── hostile and odd input ───────────────────────────────────────────────────────────────────────────────────────────


def test_a_pixel_bomb_is_never_repaired_or_expanded() -> None:
    bomb = _png_header_only(30_000, 30_000)  # 900 million pixels declared
    assert imagerepair.repair(bomb) is None
    assert imagequality.assess(bomb).judged is False
    bundle = build_bundle_sync("d1", bomb, ocr=None)
    assert bundle.state == "unreadable"


@pytest.mark.parametrize("cut", [0.3, 0.7])
def test_a_truncated_png_never_crashes_any_stage(cut: float) -> None:
    data = _bytes(_page())
    data = data[: int(len(data) * cut)]
    imagequality.assess(data)
    imagerepair.repair(data)
    assert build_bundle_sync("d1", data, ocr=None).state in {"unreadable", "ok", "detector_unavailable"}


@pytest.mark.parametrize(
    "make",
    [
        lambda: _bytes(_page(), "WEBP"),
        lambda: _bytes(_page(), "TIFF"),
        lambda: _bytes(_page(), "JPEG", quality=85),
        lambda: _bytes(_page().convert("L"), "PNG"),
        lambda: _bytes(_page().convert("P"), "PNG"),
        lambda: _bytes(_page().convert("CMYK"), "TIFF"),
        lambda: _bytes(_page().convert("RGBA"), "PNG"),
        lambda: _bytes(_page().convert("I;16"), "PNG"),
    ],
    ids=["webp", "tiff", "jpeg", "grey", "palette", "cmyk", "rgba", "16bit"],
)
def test_common_formats_and_modes_go_through_every_stage(make: object) -> None:
    data = make()  # type: ignore[operator]
    assert imagequality.assess(data).judged is True
    r = imagerepair.repair(data)
    assert r is not None
    with Image.open(io.BytesIO(r.data)) as out:
        out.load()
    assert build_bundle_sync("d1", data, ocr=None).state in {"ok", "detector_unavailable"}


def test_an_animated_image_is_read_as_its_first_frame() -> None:
    frames = [_page(600, 800), _page(600, 800).filter(ImageFilter.GaussianBlur(5))]
    data = _bytes(frames[0], "GIF", save_all=True, append_images=frames[1:], duration=100, loop=0)
    assert imagerepair.repair(data) is not None
    assert build_bundle_sync("d1", data, ocr=None).state in {"ok", "detector_unavailable", "unreadable"}


def test_a_camera_photo_with_orientation_is_turned_upright_by_repair() -> None:
    img = _page(900, 600)
    exif = Image.Exif()
    exif[0x0112] = 6
    r = imagerepair.repair(_bytes(img, "JPEG", exif=exif.tobytes()))
    assert r is not None and "orientation" in r.repairs and (r.width, r.height)[0] < (r.width, r.height)[1]
