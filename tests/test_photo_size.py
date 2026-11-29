"""Photo preparation: large photos are shrunk, small ones are left alone. No calls to Claude."""

import io

from PIL import Image

from agriflow.claude.client import count_input_tokens
from agriflow.config import settings
from agriflow.documents.validation import MAX_IMAGE_EDGE, CheckedImage, prepare_image


def _jpeg(width: int, height: int) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (40, 120, 60)).save(buffer, format="JPEG")
    return buffer.getvalue()


def test_large_photo_is_shrunk_to_the_edge_limit():
    original = CheckedImage(data=_jpeg(3000, 2000), media_type="image/jpeg")
    prepared = prepare_image(original)
    width, height = Image.open(io.BytesIO(prepared.data)).size
    assert max(width, height) == MAX_IMAGE_EDGE
    assert len(prepared.data) < len(original.data)
    assert prepared.media_type == "image/jpeg"


def test_small_photo_is_returned_unchanged():
    original = CheckedImage(data=_jpeg(640, 480), media_type="image/jpeg")
    assert prepare_image(original) is original


def test_undecodable_bytes_are_sent_as_they_are():
    original = CheckedImage(data=b"\x89PNG\r\n\x1a\n" + b"\x00" * 64, media_type="image/png")
    assert prepare_image(original) is original


def test_token_count_is_available_in_mock_mode(monkeypatch):
    monkeypatch.setattr(settings, "mock_claude", True)
    assert count_input_tokens("system text", [{"role": "user", "content": "hello"}]) > 0
