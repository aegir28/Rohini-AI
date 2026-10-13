"""The photo quality check before reading: blur, darkness, tilt, cut-off; small and blank images are not judged."""

import io

import pytest
from PIL import Image, ImageDraw, ImageFilter

from app.casemodel import imagequality


def page(width: int = 900, height: int = 1200, *, rotate: float = 0.0, margin: int = 80) -> Image.Image:
    img = Image.new("L", (width, height), 235)
    d = ImageDraw.Draw(img)
    y = margin
    while y < height - margin:
        x = margin
        while x < width - margin - 40:
            d.rectangle([x, y, x + 28, y + 9], fill=30)
            x += 38
        y += 26
    return img.rotate(rotate, fillcolor=235) if rotate else img


def png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def test_a_sharp_straight_page_is_fine() -> None:
    q = imagequality.assess(png(page()))
    assert q.judged and q.issues == [] and q.message == ""


def test_a_blurred_page_is_severe() -> None:
    q = imagequality.assess(png(page().filter(ImageFilter.GaussianBlur(14))))
    assert "blur" in q.issues and "blur" in q.severe and "steady" in q.message


def test_a_dark_page_is_severe() -> None:
    q = imagequality.assess(png(page().point(lambda p: int(p * 0.1))))
    assert "dark" in q.severe


def test_a_tilted_page_is_flagged_but_still_readable() -> None:
    q = imagequality.assess(png(page(rotate=10)))
    assert "tilt" in q.issues and "tilt" not in q.severe


def test_a_page_cut_off_at_the_edges_is_flagged() -> None:
    q = imagequality.assess(png(page(margin=0)))
    assert "cut_off" in q.issues


@pytest.mark.parametrize("img", [Image.new("L", (8, 8), 100), Image.new("L", (900, 1200), 200)])
def test_tiny_and_blank_images_are_not_judged(img: Image.Image) -> None:
    assert imagequality.assess(png(img)).issues == []


def test_garbage_bytes_are_not_a_quality_finding() -> None:
    assert imagequality.assess(b"not an image").issues == []
