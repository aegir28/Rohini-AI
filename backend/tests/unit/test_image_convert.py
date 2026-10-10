"""HEIC/HEIF -> JPEG conversion for vision APIs (OpenAI rejects HEIC). Synthetic fixture only; no network."""

import base64
import io
from pathlib import Path

import pytest
from PIL import Image
from pydantic import SecretStr

from app.ai.image_convert import for_vision_api
from app.ai.providers.openai import OpenAIChatProvider, OpenAIProvider
from app.ai.types import ChatMessage, ImagePart, ModelRequest, ProviderRejectedError

HEIC = (Path(__file__).parent.parent / "fixtures/images/real_hevc_96x96.heic").read_bytes()
KEY = SecretStr("sk-test-" + "x" * 32)


def _request(mime: str, data: bytes) -> ModelRequest:
    return ModelRequest(
        model="m",
        messages=(ChatMessage("system", "s"), ChatMessage("user", "describe")),
        images=(ImagePart(mime, data),),
    )


def _decode(url: str) -> bytes:
    return base64.b64decode(url.split(",", 1)[1])


@pytest.mark.parametrize("mime", ["image/heic", "image/heif"])
def test_heic_becomes_a_decodable_jpeg(mime: str) -> None:
    out_mime, out = for_vision_api(mime, HEIC)
    assert out_mime == "image/jpeg"
    with Image.open(io.BytesIO(out)) as img:
        assert img.format == "JPEG" and img.size == (96, 96)


@pytest.mark.parametrize("mime", ["image/jpeg", "image/png", "image/webp"])
def test_other_formats_pass_through_byte_for_byte(mime: str) -> None:
    assert for_vision_api(mime, b"raw-bytes") == (mime, b"raw-bytes")


def test_corrupt_heic_is_refused_before_any_request() -> None:
    with pytest.raises(ProviderRejectedError) as err:
        for_vision_api("image/heic", b"not an image")
    assert "provider_image_unsupported" in str(err.value)


def test_oversized_heic_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("app.ai.image_convert.MAX_PIXELS", 10)
    with pytest.raises(ProviderRejectedError):
        for_vision_api("image/heic", HEIC)


def test_responses_adapter_sends_jpeg_for_heic() -> None:
    part = OpenAIProvider(KEY).build_payload(_request("image/heic", HEIC))["input"][1]["content"][1]
    assert part["image_url"].startswith("data:image/jpeg;base64,")
    assert _decode(part["image_url"])[:2] == b"\xff\xd8"


def test_chat_adapter_sends_jpeg_for_heif() -> None:
    part = OpenAIChatProvider(KEY).build_payload(_request("image/heif", HEIC))["messages"][1]["content"][1]
    assert part["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_png_is_sent_unchanged() -> None:
    part = OpenAIChatProvider(KEY).build_payload(_request("image/png", b"\x89PNGx"))["messages"][1][
        "content"
    ][1]
    assert _decode(part["image_url"]["url"]) == b"\x89PNGx"
