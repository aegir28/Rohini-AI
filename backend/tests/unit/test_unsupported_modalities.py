"""Files the product cannot handle correctly are refused with a fixed message, never processed as something else.

DICOM (CT, MRI, X-ray series), TIFF and other formats are NOT supported. Synthetic bytes only."""

import pytest

from app.docintel.validate import sniff_mime, validate_upload

pytestmark = pytest.mark.anyio

DICOM = b"\x00" * 128 + b"DICM" + b"\x02\x00\x00\x00UL\x04\x00" + b"\x00" * 64
TIFF_LE = b"II*\x00" + b"\x00" * 64
TIFF_BE = b"MM\x00*" + b"\x00" * 64
GIF = b"GIF89a" + b"\x00" * 64
ZIP = b"PK\x03\x04" + b"\x00" * 64
EXE = b"MZ" + b"\x00" * 64


@pytest.mark.parametrize("data", [DICOM, TIFF_LE, TIFF_BE, GIF, ZIP, EXE])
def test_an_unsupported_format_is_not_recognised(data: bytes) -> None:
    assert sniff_mime(data) is None


@pytest.mark.parametrize("data", [DICOM, TIFF_LE, GIF, ZIP, EXE])
@pytest.mark.parametrize("declared", ["application/pdf", "image/png", "image/jpeg", "application/dicom"])
async def test_it_is_refused_whatever_type_the_browser_declared(data: bytes, declared: str) -> None:
    result = await validate_upload(data, declared)
    assert result.verdict == "rejected" and result.mime_type is None
    assert result.note  # a fixed, person-safe sentence
