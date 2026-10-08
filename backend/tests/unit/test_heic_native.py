"""A genuine HEIC (not renamed bytes) through upload validation. HEIC and HEIF are one family."""

import logging
from pathlib import Path

import pytest

from app.docintel.validate import sniff_mime, validate_upload

pytestmark = pytest.mark.anyio

REAL_HEIC = (Path(__file__).parents[1] / "fixtures" / "images" / "real_hevc_96x96.heic").read_bytes()


def test_the_native_fixture_is_a_real_heic() -> None:
    assert REAL_HEIC[4:12] == b"ftypheic"
    assert sniff_mime(REAL_HEIC[:1024]) == "image/heic"


@pytest.mark.parametrize("declared", ["image/heic", "image/heif"])
async def test_a_real_heic_is_accepted_under_either_label_and_stored_as_sniffed(declared: str) -> None:
    result = await validate_upload(REAL_HEIC, declared)
    assert result.verdict == "ok"
    assert result.mime_type == "image/heic"


@pytest.mark.parametrize("declared", ["image/jpeg", "image/png", "application/pdf", "image/webp"])
async def test_a_real_heic_declared_as_another_family_is_rejected(declared: str) -> None:
    assert (await validate_upload(REAL_HEIC, declared)).verdict == "rejected"


async def test_a_mif1_header_is_accepted_as_heif_under_a_heic_label() -> None:
    data = bytearray(REAL_HEIC)
    data[8:12] = b"mif1"  # header-level only: the container is the same, so this is NOT native-HEIF coverage
    result = await validate_upload(bytes(data), "image/heic")
    assert (result.verdict, result.mime_type) == ("ok", "image/heif")


async def test_avif_is_not_passed_off_as_heic() -> None:
    data = bytearray(REAL_HEIC)
    data[8:12] = b"avif"
    assert (await validate_upload(bytes(data), "image/heic")).verdict == "rejected"


async def test_a_truncated_heic_is_rejected_and_nothing_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.DEBUG):
        result = await validate_upload(REAL_HEIC[:40], "image/heic")
    assert result.verdict == "rejected"
    assert REAL_HEIC[:40].hex() not in caplog.text
