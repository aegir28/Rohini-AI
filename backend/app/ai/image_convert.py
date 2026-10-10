"""Images in a form every provider accepts.

Phones save HEIC / HEIF; Gemini reads them, OpenAI's vision input does not (HTTP 400). Such an
image is decoded locally and re-encoded as JPEG before it goes in a request: EXIF orientation is
applied and the re-encode drops metadata (location, device, time). JPEG, PNG and WebP pass through
byte for byte. An image that cannot be decoded is refused here, BEFORE any paid request is made.
"""

import io

from app.ai.types import ProviderRejectedError

HEIF_MIMES = frozenset({"image/heic", "image/heif"})
JPEG_QUALITY = 90
MAX_PIXELS = 60_000_000  # a decoded photo larger than this is refused rather than expanded in memory


def for_vision_api(mime_type: str, data: bytes) -> tuple[str, bytes]:
    """(mime type, bytes) to send to a provider whose vision input takes JPEG, PNG and WebP."""
    if mime_type not in HEIF_MIMES:
        return mime_type, data
    try:
        from PIL import Image, ImageOps
        from pillow_heif import register_heif_opener

        register_heif_opener()
        with Image.open(io.BytesIO(data)) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ProviderRejectedError("provider_image_unsupported")
            upright = ImageOps.exif_transpose(image).convert("RGB")
        out = io.BytesIO()
        upright.save(out, format="JPEG", quality=JPEG_QUALITY)
    except ProviderRejectedError:
        raise
    except Exception:  # an undecodable or hostile file: refused, and nothing about it is echoed
        raise ProviderRejectedError("provider_image_unsupported") from None
    return "image/jpeg", out.getvalue()
