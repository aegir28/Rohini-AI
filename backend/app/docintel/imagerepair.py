"""Repair a photo or scan BEFORE it is read: straighten, resize, lighten, add contrast, remove noise, sharpen.

The ORIGINAL upload is never changed (it stays in storage just as the person sent it); this builds a derived
copy that is easier to read, and says exactly which repairs were made. Pure code (Pillow only): no model, no
network, no diagnosis. A repair only makes existing marks clearer; it never adds, removes or redraws writing,
so a value that is not visible in the original can never appear in the copy.

Order matters and follows standard document-image practice:
  1. camera orientation (EXIF)  2. size (big photos down, tiny scans up)  3. tilt (deskew)
  4. light and contrast (dark or washed-out photos)  5. noise (dark or enlarged photos)  6. sharpening (blur)
"""

import io
import logging
from dataclasses import dataclass, field

from PIL import Image, ImageChops, ImageFilter, ImageOps, ImageStat

from app.casemodel import imagequality

logger = logging.getLogger("advisorai.docintel")

MAX_LONG_SIDE = 2200  # bigger photos are slower to read and gain nothing for text; handwriting stays legible
MIN_SHORT_SIDE = 900  # small scans are enlarged (at most 2x) so thin strokes survive
MAX_UPSCALE = 2.0
DESKEW_MIN_DEGREES = 1.5  # smaller tilts do not hurt reading; rotating would only soften the strokes
DARK_BRIGHTNESS = 95.0  # mean 0-255 below which the copy is lightened
LOW_CONTRAST_STDDEV = 45.0  # a washed-out or grey photo: stretch its levels
JPEG_QUALITY = 90
MAX_PIXELS = 60_000_000  # a decompression bomb is refused, not repaired


@dataclass
class Repaired:
    data: bytes
    mime_type: str
    repairs: list[str] = field(default_factory=list)  # orientation | downscaled | upscaled | deskewed | ...
    before: dict[str, float] = field(default_factory=dict)
    after: dict[str, float] = field(default_factory=dict)
    width: int = 0
    height: int = 0

    @property
    def enhanced(self) -> bool:
        """True when the picture itself was improved (not only turned upright or resized)."""
        return any(r not in ("orientation", "downscaled", "upscaled", "format") for r in self.repairs)


def _signed_tilt(gray: Image.Image) -> float:
    """The rotation (degrees) that lines the rows of text up best; 0 when nothing stands out. Same search as
    the quality check, but it keeps the sign so the copy can be turned back."""
    small = ImageOps.autocontrast(gray.resize((320, max(1, int(320 * gray.height / gray.width)))))
    scores: list[tuple[float, float]] = []
    for tenth in range(-120, 121, 5):  # -12 .. +12 degrees in half-degree steps
        angle = tenth / 10
        rows = small.rotate(angle, resample=Image.Resampling.BILINEAR, fillcolor=255).resize(
            (1, small.height), Image.Resampling.BOX
        )
        scores.append((float(ImageStat.Stat(rows).var[0]), angle))
    best_var, best_angle = max(scores)
    flat = next((v for v, a in scores if a == 0.0), best_var)
    # Only a clear improvement over "as is" counts: a page of pictures or one word has no text rows to align.
    return best_angle if best_var > flat * 1.08 else 0.0


def _even_out_light(img: Image.Image) -> Image.Image:
    """Lift the shaded part of a page toward the paper's own brightness (a shadow, a lamp on one side).

    The paper level is estimated at low resolution (a wide max filter ignores the writing); only the MISSING
    brightness is added back, so the paper becomes even and the writing keeps its darkness. Nothing is drawn
    or removed."""
    small = img.resize((max(8, img.width // 8), max(8, img.height // 8)), Image.Resampling.BOX)
    paper = small.filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(4))
    paper = paper.resize(img.size, Image.Resampling.BICUBIC)
    return ImageChops.add(img, ImageChops.invert(paper))


def _flatten(img: Image.Image) -> Image.Image:
    if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
        rgba = img.convert("RGBA")
        bg = Image.new("RGB", rgba.size, (255, 255, 255))
        bg.paste(rgba, mask=rgba.split()[-1])
        return bg
    return img.convert("RGB")


def repair(data: bytes) -> Repaired | None:
    """A cleaner copy of the image, or None when it cannot be opened as an image (the reader decides then)."""
    try:
        with Image.open(io.BytesIO(data)) as probe:
            if probe.width * probe.height > MAX_PIXELS:
                return None
        img: Image.Image = Image.open(io.BytesIO(data))
        img.load()
    # broad on purpose: a failed repair means "use the original"; never fails the document
    except Exception:
        return None
    if min(img.size) < imagequality.MIN_SIDE:
        return None  # too small to judge or repair (an icon, a thumbnail): read as it is
    repairs: list[str] = []
    before_q = imagequality.assess(data)
    if _exif_rotated(img):
        repairs.append("orientation")
    upright = ImageOps.exif_transpose(img)
    img = _flatten(upright if upright is not None else img)

    long_side, short_side = max(img.size), min(img.size)
    if long_side > MAX_LONG_SIDE:
        scale = MAX_LONG_SIDE / long_side
        img = img.resize(
            (max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.Resampling.LANCZOS
        )
        repairs.append("downscaled")
    elif short_side < MIN_SHORT_SIDE and short_side >= imagequality.MIN_SIDE:
        scale = min(MAX_UPSCALE, MIN_SHORT_SIDE / short_side)
        img = img.resize((round(img.width * scale), round(img.height * scale)), Image.Resampling.LANCZOS)
        repairs.append("upscaled")

    gray = img.convert("L")
    if min(gray.size) >= imagequality.MIN_SIDE and ImageStat.Stat(gray).var[0] >= 1.0:
        angle = _signed_tilt(gray)
        if abs(angle) >= DESKEW_MIN_DEGREES:
            img = img.rotate(angle, resample=Image.Resampling.BICUBIC, expand=True, fillcolor=(255, 255, 255))
            repairs.append("deskewed")
            gray = img.convert("L")

        if "shadow" in imagequality.assess(data).issues:
            img = _even_out_light(img)
            repairs.append("light_evened")
            gray = img.convert("L")

        stat = ImageStat.Stat(gray)
        mean, stddev = float(stat.mean[0]), float(stat.stddev[0])
        dark = mean < DARK_BRIGHTNESS
        if dark:
            # Lift the shadows more than the highlights (gamma): ink stays dark while the paper becomes light.
            gamma = max(0.45, min(0.9, mean / DARK_BRIGHTNESS * 0.9))
            lut = [round(255 * ((i / 255) ** gamma)) for i in range(256)]
            img = img.point(lut * 3)
            repairs.append("brightened")
        if dark or stddev < LOW_CONTRAST_STDDEV:
            img = ImageOps.autocontrast(img, cutoff=1)
            repairs.append("contrast")
        if dark or "upscaled" in repairs:
            img = img.filter(ImageFilter.MedianFilter(3))  # grain from a dark sensor or from enlarging
            repairs.append("denoised")
        if "blur" in before_q.issues:
            img = img.filter(ImageFilter.UnsharpMask(radius=2, percent=170, threshold=2))
            repairs.append("sharpened")

    out = io.BytesIO()
    img.save(out, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    fixed = out.getvalue()
    after_q = imagequality.assess(fixed)
    return Repaired(
        data=fixed,
        mime_type="image/jpeg",
        repairs=repairs,
        before={**before_q.metrics, "severe": float(len(before_q.severe))},
        after={**after_q.metrics, "severe": float(len(after_q.severe))},
        width=img.width,
        height=img.height,
    )


def _exif_rotated(img: Image.Image) -> bool:
    try:
        return int(img.getexif().get(0x0112, 1)) not in (0, 1)
    # broad on purpose: a failed repair means "use the original"; never fails the document
    except Exception:
        return False
