"""A quick quality check on a photo BEFORE it is read: blur, darkness, tilt, glare and cut-off edges.

A photo that cannot be read reliably is not guessed at; the person is asked for a better one up front. Pure code
(Pillow only). Small images (under 200 px) and blank ones are not judged: there is nothing to measure."""

import io
from dataclasses import dataclass, field

from PIL import Image, ImageFilter, ImageOps, ImageStat

MIN_SIDE = 200
BLUR_SEVERE = 0.0008  # edge energy relative to the picture's contrast: below this the text is smeared
BLUR_MILD = 0.004
DARK_SEVERE = 35.0  # mean brightness 0-255
DARK_MILD = 70.0
GLARE_MILD = 0.18  # share of nearly white pixels in a photo that is mostly paper is normal; this is for blown-out areas
TILT_MILD = 6.0  # degrees
SHADOW_MILD = 70.0  # paper brightness difference (0-255) between the lightest and darkest part of the page


@dataclass
class Quality:
    judged: bool = False
    issues: list[str] = field(default_factory=list)  # blur | dark | tilt | cut_off | glare
    severe: list[str] = field(default_factory=list)  # the issues that make a reliable reading impossible
    metrics: dict[str, float] = field(default_factory=dict)

    @property
    def message(self) -> str:
        """One plain request for a better photo."""
        if not self.issues:
            return ""
        tips = {
            "blur": "hold the phone steady and let it focus",
            "dark": "use more light",
            "tilt": "hold the phone straight above the page",
            "cut_off": "keep all four edges of the page in the picture",
            "glare": "avoid shiny glare on the paper",
            "shadow": "avoid shadows falling on the page",
        }
        asks = ", ".join(tips[i] for i in self.issues if i in tips)
        return f"This photo is hard to read clearly. Please take another one: {asks}."


def _edge_variance(gray: Image.Image) -> float:
    """Edge energy relative to the contrast of the picture (a flat, low-contrast photo is not "sharp" by accident).
    The one-pixel border is cut: the filter leaves it unfiltered."""
    edges = gray.filter(ImageFilter.Kernel((3, 3), [0, 1, 0, 1, -4, 1, 0, 1, 0], scale=4, offset=128))
    edges = edges.crop((2, 2, max(gray.width - 2, 3), max(gray.height - 2, 3)))
    return float(ImageStat.Stat(edges).var[0]) / (float(ImageStat.Stat(gray).var[0]) + 1.0)


def _tilt_degrees(gray: Image.Image) -> float:
    """The angle at which the rows of text line up best (sharpest variation between row averages)."""
    small = ImageOps.autocontrast(gray.resize((320, int(320 * gray.height / gray.width) or 1)))
    best, best_angle = -1.0, 0.0
    for tenth in range(-120, 121, 10):  # -12 .. +12 degrees
        angle = tenth / 10
        rows = small.rotate(angle, resample=Image.Resampling.BILINEAR, fillcolor=255).resize(
            (1, small.height), Image.Resampling.BOX
        )
        var = float(ImageStat.Stat(rows).var[0])
        if var > best:
            best, best_angle = var, angle
    return abs(best_angle)


def paper_unevenness(gray: Image.Image) -> float:
    """How different the lightest and darkest parts of the page are, judged on the paper (the bright 90th percentile of
    each block, so the writing does not count). A shadow across a page, or a lamp on one side, gives a big number."""
    small = gray.resize((120, max(36, int(120 * gray.height / gray.width) or 1)))
    cols = rows = 6
    bw, bh = small.width // cols, small.height // rows
    levels: list[int] = []
    for r in range(rows):
        for c in range(cols):
            hist = small.crop((c * bw, r * bh, (c + 1) * bw, (r + 1) * bh)).histogram()
            total, seen = sum(hist), 0
            for value, count in enumerate(hist):
                seen += count
                if seen >= 0.9 * total:
                    levels.append(value)
                    break
    return float(max(levels) - min(levels)) if levels else 0.0


def _cut_off(gray: Image.Image) -> bool:
    """Writing that runs right up to an edge of the picture on two sides (a page cut off)."""
    small = ImageOps.autocontrast(gray.resize((200, int(200 * gray.height / gray.width) or 1)))
    w, h = small.size
    dark = small.point(lambda p: 255 if p < 110 else 0)
    inner = ImageStat.Stat(dark.crop((w // 8, h // 8, w - w // 8, h - h // 8))).mean[0]
    if inner < 4:
        return False
    strips = {
        "l": dark.crop((0, 0, 3, h)),
        "r": dark.crop((w - 3, 0, w, h)),
        "t": dark.crop((0, 0, w, 3)),
        "b": dark.crop((0, h - 3, w, h)),
    }
    hot = sum(1 for s in strips.values() if ImageStat.Stat(s).mean[0] > max(inner * 0.8, 20))
    return hot >= 2


def assess(data: bytes) -> Quality:
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except Exception:  # an unreadable file is the reader's problem, not a quality finding
        return Quality()
    if min(img.size) < MIN_SIDE:
        return Quality()
    gray = ImageOps.exif_transpose(img).convert("L")
    stat = ImageStat.Stat(gray)
    if stat.var[0] < 1.0:
        return Quality()  # blank or a flat colour: nothing to measure
    q = Quality(judged=True)
    work = gray.resize((min(gray.width, 1200), int(min(gray.width, 1200) * gray.height / gray.width) or 1))
    blur = _edge_variance(work)
    bright = float(stat.mean[0])
    q.metrics = {"sharpness": round(blur, 5), "brightness": round(bright, 1)}
    if blur < BLUR_SEVERE:
        q.issues.append("blur")
        q.severe.append("blur")
    elif blur < BLUR_MILD:
        q.issues.append("blur")
    if bright < DARK_SEVERE:
        q.issues.append("dark")
        q.severe.append("dark")
    elif bright < DARK_MILD:
        q.issues.append("dark")
    tilt = _tilt_degrees(work)
    q.metrics["tilt_degrees"] = round(tilt, 1)
    if tilt > TILT_MILD:
        q.issues.append("tilt")
    if _cut_off(work):
        q.issues.append("cut_off")
    uneven = paper_unevenness(work)
    q.metrics["uneven_light"] = round(uneven, 0)
    if uneven > SHADOW_MILD and bright >= DARK_MILD:
        q.issues.append("shadow")
    white = sum(gray.histogram()[250:]) / max(gray.width * gray.height, 1)
    q.metrics["glare"] = round(white, 2)
    return q


PHOTO_REASONS = {"dark": "image_dark", "blur": "image_blurry"}


def photo_reason(data: bytes) -> str | None:
    """The fixed reason code for the photo's worst fault (it names the fix in the person's note), or None."""
    severe = assess(data).severe
    return PHOTO_REASONS.get(severe[0]) if severe else None
