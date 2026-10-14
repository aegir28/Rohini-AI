"""SEVO-IMG-REPAIR: a poor photo is cleaned up (straightened, resized, lightened, sharpened) and READ, instead of
being turned away; only a photo that is still unreadable after repair is refused. The upload itself never changes,
and a repair can only make existing marks clearer: it never adds writing. All images here are drawn by code."""

import io
import json

import pytest
from PIL import Image, ImageDraw, ImageFilter, ImageStat

from app.ai.providers.fake import FakeProvider
from app.ai.types import CallContext
from app.casemodel import imagequality
from app.docintel import imagerepair
from app.orchestration import image_evidence as ie
from tests.image_support import analysis

pytestmark = pytest.mark.anyio


def _page(width: int = 1400, height: int = 1800) -> Image.Image:
    img = Image.new("RGB", (width, height), "white")
    d = ImageDraw.Draw(img)
    for i in range(28):
        y = 60 + i * 60
        d.rectangle((80, y, 80 + 900 - (i % 5) * 90, y + 22), fill="black")  # rows of "text"
    return img


def _bytes(img: Image.Image, fmt: str = "PNG") -> bytes:
    out = io.BytesIO()
    img.save(out, fmt)
    return out.getvalue()


def test_a_clean_page_is_left_as_it_is() -> None:
    r = imagerepair.repair(_bytes(_page()))
    assert r is not None and r.repairs == [] and not r.enhanced


@pytest.mark.parametrize("angle", [5.0, -4.0, 8.0])
def test_a_tilted_page_is_turned_straight(angle: float) -> None:
    tilted = _page().rotate(angle, expand=True, fillcolor="white")
    r = imagerepair.repair(_bytes(tilted))
    assert r is not None and "deskewed" in r.repairs
    left = imagerepair._signed_tilt(Image.open(io.BytesIO(r.data)).convert("L"))
    assert abs(left) <= 1.0, left


def test_a_dark_photo_is_lightened_and_no_longer_too_dark_to_read() -> None:
    dark = _page().point(lambda p: int(p * 0.12))
    assert "dark" in imagequality.assess(_bytes(dark)).severe
    r = imagerepair.repair(_bytes(dark))
    assert r is not None and {"brightened", "contrast"} <= set(r.repairs)
    assert not imagequality.assess(r.data).severe


def test_a_blurry_photo_is_sharpened() -> None:
    blurry = _page().filter(ImageFilter.GaussianBlur(2.5))
    r = imagerepair.repair(_bytes(blurry))
    assert r is not None and "sharpened" in r.repairs


def test_a_huge_photo_is_made_smaller_and_a_tiny_scan_bigger() -> None:
    big = imagerepair.repair(_bytes(_page().resize((4200, 5400))))
    assert (
        big is not None
        and "downscaled" in big.repairs
        and max(big.width, big.height) <= imagerepair.MAX_LONG_SIDE
    )
    small = imagerepair.repair(_bytes(_page().resize((350, 450))))
    assert small is not None and "upscaled" in small.repairs and min(small.width, small.height) <= 900


def test_camera_orientation_is_applied() -> None:
    img = _page()
    exif = img.getexif()
    exif[0x0112] = 6  # "rotate 90" as phones record it
    out = io.BytesIO()
    img.save(out, "JPEG", exif=exif)
    r = imagerepair.repair(out.getvalue())
    assert r is not None and "orientation" in r.repairs and r.width > r.height


def test_a_repair_never_adds_writing_to_a_blank_page() -> None:
    blank = Image.new("RGB", (1200, 1600), (250, 250, 250))
    r = imagerepair.repair(_bytes(blank))
    assert r is not None
    assert (
        ImageStat.Stat(Image.open(io.BytesIO(r.data)).convert("L")).extrema[0][0] > 200
    )  # still no dark marks


def test_something_that_is_not_an_image_is_left_to_the_reader() -> None:
    assert imagerepair.repair(b"not an image at all") is None


def test_the_original_upload_is_never_changed() -> None:
    data = _bytes(_page().point(lambda p: int(p * 0.2)))
    before = bytes(data)
    imagerepair.repair(data)
    assert data == before


async def test_a_dark_photo_that_repair_can_fix_is_read_not_refused() -> None:
    from tests.ai_support import make_gateway

    dark = _bytes(_page().point(lambda p: int(p * 0.12)))
    provider = FakeProvider(responder=lambda _: json.dumps(analysis("report_photo")))
    gw, provider, _, _ = make_gateway(provider)
    refused, _ = await ie.analyze(
        gw, data=dark, mime_type="image/png", image_id="IMG-001", doc_id="d", context=CallContext()
    )
    assert (
        refused.reason_code == "image_quality_poor" and not provider.requests
    )  # as before: no repair, no read
    fixed = imagerepair.repair(dark)
    assert fixed is not None
    ev, _ = await ie.analyze(
        gw,
        data=dark,
        mime_type="image/png",
        image_id="IMG-001",
        doc_id="d",
        context=CallContext(),
        repaired=fixed.data,
    )
    assert ev.status == "ok" and len(provider.requests) == 1
    sent = provider.requests[0].images[0]
    assert sent.mime_type == "image/jpeg" and sent.data == fixed.data  # the repaired copy is what is read
    assert ev.mime_type == "image/png"  # the record keeps the original's type


async def test_a_photo_still_unreadable_after_repair_is_refused_with_an_honest_message() -> None:
    from tests.ai_support import make_gateway

    still_dark = _bytes(
        _page().point(lambda p: int(p * 0.12)), "JPEG"
    )  # what a repair that could not help returns
    assert imagequality.assess(still_dark).severe
    gw, provider, _, _ = make_gateway(FakeProvider(responder=lambda _: json.dumps(analysis())))
    ev, _ = await ie.analyze(
        gw,
        data=still_dark,
        mime_type="image/png",
        image_id="IMG-001",
        doc_id="d",
        context=CallContext(),
        repaired=still_dark,
    )
    assert ev.reason_code == "image_quality_poor" and not provider.requests  # never guessed at
    assert ev.limitations[0].startswith("We cleaned up this photo automatically")


def test_a_page_with_a_shadow_over_one_side_is_evened_out() -> None:
    from PIL import ImageChops

    page = _page().point(lambda p: int(p * 0.92))
    ramp = Image.linear_gradient("L").rotate(90).resize(page.size).point(lambda v: int(110 + v * 0.57))
    shaded = ImageChops.multiply(page, Image.merge("RGB", [ramp] * 3))
    data = _bytes(shaded, "JPEG")
    assert "shadow" in imagequality.assess(data).issues
    r = imagerepair.repair(data)
    assert r is not None and "light_evened" in r.repairs
    assert r.after["uneven_light"] < r.before["uneven_light"] / 3


def test_the_photo_fault_names_the_fix_in_a_fixed_reason_code() -> None:
    assert imagequality.photo_reason(_bytes(_page().point(lambda p: int(p * 0.12)), "JPEG")) == "image_dark"
    assert imagequality.photo_reason(_bytes(_page().filter(ImageFilter.GaussianBlur(9)), "JPEG")) in (
        "image_blurry",
        None,
    )
    assert imagequality.photo_reason(_bytes(_page())) is None


@pytest.mark.parametrize(
    "data",
    [b"", b"not an image at all", b"\x89PNG\r\n\x1a\n" + b"\x00" * 50, b"%PDF-1.4 fake" * 20],
    ids=["empty", "text", "truncated_png", "fake_extension"],
)
def test_a_corrupt_or_fake_file_is_never_repaired_or_crashes(data: bytes) -> None:
    assert imagerepair.repair(data) is None
    assert imagequality.assess(data).judged is False


def test_a_tiny_or_huge_image_is_handled_without_error() -> None:
    assert imagerepair.repair(_bytes(Image.new("RGB", (40, 40), "white"))) is None
    big = imagerepair.repair(_bytes(_page(4200, 5400), "JPEG"))
    assert big is not None and "downscaled" in big.repairs and max(big.width, big.height) <= 2200


def test_a_repair_never_adds_writing_where_the_page_was_blank() -> None:
    """Never-invent guard: a blank dark page stays blank-ish (no marks appear out of nothing)."""
    blank = Image.new("RGB", (1200, 1600), (30, 30, 30))
    r = imagerepair.repair(_bytes(blank, "JPEG"))
    if r is not None:
        out = Image.open(io.BytesIO(r.data)).convert("L")
        assert ImageStat.Stat(out).stddev[0] < 12, "no strokes were drawn"
