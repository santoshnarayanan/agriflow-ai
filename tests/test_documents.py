"""Phase 7 tests: upload checks, image diagnosis, and PDF questions with citations.

Mock mode is on by default, so no credits are spent. The real-request tests replace the
SDK client with a fake and check exactly what would be sent.
"""

from types import SimpleNamespace
from uuid import uuid4

import pytest

from agriflow.claude import client as claude_client
from agriflow.config import settings
from agriflow.documents.validation import MAX_IMAGE_BYTES, MAX_PDF_BYTES, check_image, check_pdf
from agriflow.services.errors import BusinessRuleError

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 64
PDF = b"%PDF-1.4\n" + b"\x00" * 64


@pytest.fixture(autouse=True)
def mock_mode(monkeypatch):
    monkeypatch.setattr(settings, "mock_claude", True)


# --- Validation ---------------------------------------------------------

@pytest.mark.parametrize(("data", "media"), [(PNG, "image/png"), (JPEG, "image/jpeg"), (WEBP, "image/webp")])
def test_real_image_types_are_accepted(data, media):
    assert check_image(data).media_type == media


def test_text_renamed_as_image_is_rejected():
    with pytest.raises(BusinessRuleError):
        check_image(b"#!/bin/sh\necho hello\n")


def test_empty_and_oversized_images_are_rejected():
    with pytest.raises(BusinessRuleError):
        check_image(b"")
    with pytest.raises(BusinessRuleError):
        check_image(PNG + b"\x00" * MAX_IMAGE_BYTES)


def test_pdf_must_start_with_pdf_header():
    assert check_pdf(PDF) == PDF
    with pytest.raises(BusinessRuleError):
        check_pdf(b"<html>not a pdf</html>")
    with pytest.raises(BusinessRuleError):
        check_pdf(PDF + b"\x00" * MAX_PDF_BYTES)


# --- Diagnosis endpoint -------------------------------------------------

def test_diagnosis_returns_structured_assessment_in_mock_mode(client):
    response = client.post("/diagnoses", files={"image": ("leaf.png", PNG, "image/png")})
    assert response.status_code == 200
    body = response.json()
    assert body["seek_expert"] is True
    assert isinstance(body["likely_issues"], list)


def test_disguised_file_is_rejected_by_the_endpoint(client):
    response = client.post(
        "/diagnoses", files={"image": ("leaf.jpg", b"echo not an image", "image/jpeg")}
    )
    assert response.status_code == 422


def test_diagnosis_for_unknown_field_returns_404(client):
    response = client.post(
        "/diagnoses",
        files={"image": ("leaf.png", PNG, "image/png")},
        data={"field_id": str(uuid4())},
    )
    assert response.status_code == 404


def test_diagnosis_sends_the_image_as_an_image_block(monkeypatch):
    from agriflow.documents.schemas import DiagnosisAssessment
    from agriflow.documents.validation import CheckedImage
    from agriflow.services.diagnosis_service import DiagnosisService

    monkeypatch.setattr(settings, "mock_claude", False)
    sent = {}

    class FakeMessages:
        def parse(self, **kwargs):
            sent.update(kwargs)
            return SimpleNamespace(
                stop_reason="end_turn",
                parsed_output=DiagnosisAssessment(
                    summary="s", likely_issues=[], confidence="low",
                    recommended_steps=[], photo_limitations=[], seek_expert=True,
                ),
                usage=SimpleNamespace(input_tokens=1, output_tokens=1),
            )

    monkeypatch.setattr(claude_client, "get_client", lambda: SimpleNamespace(messages=FakeMessages()))
    service = DiagnosisService(fields=None, crops=None)
    service.diagnose(CheckedImage(data=PNG, media_type="image/png"))

    block = sent["messages"][0]["content"][0]
    assert block["type"] == "image"
    assert block["source"]["media_type"] == "image/png"


# --- Soil report endpoint -----------------------------------------------

def test_soil_report_returns_answer_with_citation_in_mock_mode(client):
    response = client.post(
        "/soil-reports/ask",
        files={"pdf": ("report.pdf", PDF, "application/pdf")},
        data={"question": "What is the soil pH?"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["citations"][0]["page"] == 1
    assert body["answer"]


def test_soil_report_rejects_a_non_pdf(client):
    response = client.post(
        "/soil-reports/ask",
        files={"pdf": ("report.pdf", b"plain text", "application/pdf")},
        data={"question": "Anything?"},
    )
    assert response.status_code == 422


def test_soil_report_rejects_an_empty_question(client):
    response = client.post(
        "/soil-reports/ask",
        files={"pdf": ("report.pdf", PDF, "application/pdf")},
        data={"question": ""},
    )
    assert response.status_code == 422


def test_pdf_request_enables_citations_and_maps_page_locations(monkeypatch):
    monkeypatch.setattr(settings, "mock_claude", False)
    sent = {}

    citation = SimpleNamespace(
        type="page_location", cited_text="pH should be 6.5", document_title="report.pdf",
        start_page_number=3, end_page_number=3,
    )
    block = SimpleNamespace(type="text", text="The pH target is 6.5.", citations=[citation])

    class FakeMessages:
        def create(self, **kwargs):
            sent.update(kwargs)
            return SimpleNamespace(
                content=[block], stop_reason="end_turn", usage=SimpleNamespace(input_tokens=1, output_tokens=1)
            )

    monkeypatch.setattr(claude_client, "get_client", lambda: SimpleNamespace(messages=FakeMessages()))
    answer, citations = claude_client.ask_with_document("sys", "What pH?", PDF, "report.pdf")

    document = sent["messages"][0]["content"][0]
    assert document["type"] == "document"
    assert document["citations"] == {"enabled": True}
    assert answer == "The pH target is 6.5."
    assert citations == [{"quote": "pH should be 6.5", "document": "report.pdf", "page": 3}]


def test_document_request_turns_thinking_off_and_uses_document_limit(monkeypatch):
    monkeypatch.setattr(settings, "mock_claude", False)
    sent = {}

    block = SimpleNamespace(type="text", text="Nitrogen is 238 lb/ac.", citations=None)

    class FakeMessages:
        def create(self, **kwargs):
            sent.update(kwargs)
            return SimpleNamespace(
                content=[block], stop_reason="end_turn",
                usage=SimpleNamespace(input_tokens=1, output_tokens=1),
            )

    monkeypatch.setattr(claude_client, "get_client", lambda: SimpleNamespace(messages=FakeMessages()))
    claude_client.ask_with_document("sys", "Nitrogen?", PDF, "report.pdf")
    assert sent["thinking"] == {"type": "disabled"}
    assert sent["max_tokens"] == settings.max_document_tokens


def test_cut_off_document_answer_raises_a_clear_error(monkeypatch):
    monkeypatch.setattr(settings, "mock_claude", False)

    class FakeMessages:
        def create(self, **kwargs):
            return SimpleNamespace(
                content=[], stop_reason="max_tokens",
                usage=SimpleNamespace(input_tokens=1, output_tokens=1),
            )

    monkeypatch.setattr(claude_client, "get_client", lambda: SimpleNamespace(messages=FakeMessages()))
    with pytest.raises(claude_client.ModelReplyError):
        claude_client.ask_with_document("sys", "Nitrogen?", PDF, "report.pdf")
