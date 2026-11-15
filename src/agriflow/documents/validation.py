"""Check uploads by their contents, not their file names or declared types.

A file named "photo.jpg" that is really a script is rejected. Every check runs before
the bytes are sent to Claude, so bad or oversized input costs nothing.
"""

from dataclasses import dataclass

from agriflow.services.errors import BusinessRuleError

MAX_IMAGE_BYTES = 5 * 1024 * 1024
MAX_PDF_BYTES = 10 * 1024 * 1024


@dataclass(frozen=True)
class CheckedImage:
    data: bytes
    media_type: str


def _image_media_type(data: bytes) -> str | None:
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def check_image(data: bytes) -> CheckedImage:
    if not data:
        raise BusinessRuleError("The image file is empty")
    if len(data) > MAX_IMAGE_BYTES:
        raise BusinessRuleError("The image is larger than 5 MB")
    media_type = _image_media_type(data)
    if media_type is None:
        raise BusinessRuleError("Upload a JPEG, PNG or WebP image")
    return CheckedImage(data=data, media_type=media_type)


def check_pdf(data: bytes) -> bytes:
    if not data:
        raise BusinessRuleError("The PDF file is empty")
    if len(data) > MAX_PDF_BYTES:
        raise BusinessRuleError("The PDF is larger than 10 MB")
    if not data.startswith(b"%PDF-"):
        raise BusinessRuleError("Upload a PDF file")
    return data
