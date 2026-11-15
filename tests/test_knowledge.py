"""Phase 8 tests: chunking, embeddings, vector search, and answers that cite passages.

Mock mode is on, so no Voyage or Claude calls are made. The mock embedding gives identical
text an identical vector, which lets the search be tested exactly.
"""

from types import SimpleNamespace

import pytest

from agriflow.claude import client as claude_client
from agriflow.config import settings
from agriflow.embeddings.voyage import embed_documents, embed_query
from agriflow.knowledge.chunking import passages_from_pages, passages_from_pdf, split_text
from agriflow.repositories.knowledge_repository import KnowledgeRepository
from agriflow.services.errors import BusinessRuleError
from agriflow.services.knowledge_service import KnowledgeService


@pytest.fixture(autouse=True)
def mock_mode(monkeypatch):
    monkeypatch.setattr(settings, "mock_claude", True)


def make_pdf(pages: list[str]) -> bytes:
    """Build a small valid PDF with one line of text per page (empty string means no text)."""

    def escape(text: str) -> str:
        return text.replace("\\", "\\\\").replace("(", r"\(").replace(")", r"\)")

    n = len(pages)
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(n))
    objects: dict[int, str] = {
        1: "<< /Type /Catalog /Pages 2 0 R >>",
        2: f"<< /Type /Pages /Kids [{kids}] /Count {n} >>",
        3: "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    }
    for i, text in enumerate(pages):
        page_id, content_id = 4 + 2 * i, 5 + 2 * i
        stream = f"BT /F1 12 Tf 20 100 Td ({escape(text)}) Tj ET" if text else ""
        objects[page_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] /Contents {content_id} 0 R "
            "/Resources << /Font << /F1 3 0 R >> >> >>"
        )
        objects[content_id] = f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream"

    buffer = b"%PDF-1.4\n"
    offsets = {}
    for object_id in sorted(objects):
        offsets[object_id] = len(buffer)
        buffer += f"{object_id} 0 obj\n{objects[object_id]}\nendobj\n".encode("latin-1")
    size = max(objects) + 1
    xref_at = len(buffer)
    xref = f"xref\n0 {size}\n0000000000 65535 f \n" + "".join(
        f"{offsets[i]:010d} 00000 n \n" for i in range(1, size)
    )
    buffer += xref.encode("latin-1")
    buffer += f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{xref_at}\n%%EOF\n".encode("latin-1")
    return buffer


# --- Chunking -----------------------------------------------------------

def test_long_text_is_split_within_the_limit():
    pieces = split_text("soil moisture " * 200, max_chars=300)
    assert len(pieces) > 1
    assert all(len(p) <= 300 for p in pieces)


def test_passages_keep_their_page_numbers_and_skip_empty_pages():
    passages = passages_from_pages(["Soil pH is low.", "", "Nitrogen is high."])
    assert [(p.page, p.text) for p in passages] == [
        (1, "Soil pH is low."),
        (3, "Nitrogen is high."),
    ]


def test_pdf_text_is_read_page_by_page():
    passages = passages_from_pdf(make_pdf(["Apply lime before sowing.", "Check drainage in spring."]))
    assert [p.page for p in passages] == [1, 2]
    assert "lime" in passages[0].text


def test_pdf_without_text_is_refused_with_a_clear_message():
    with pytest.raises(BusinessRuleError, match="No text was found"):
        passages_from_pdf(make_pdf(["", ""]))


# --- Embeddings (mock) --------------------------------------------------

def test_same_text_gives_the_same_normalised_vector():
    first = embed_query("check soil pH")
    second = embed_query("check soil pH")
    assert first == second
    assert len(first) == settings.embedding_dimensions
    assert abs(sum(v * v for v in first) - 1.0) < 1e-9


def test_documents_and_queries_are_embedded_in_batches():
    vectors = embed_documents([f"passage {i}" for i in range(40)])
    assert len(vectors) == 40


# --- Vector search and answers (database) -------------------------------

def _service(session) -> KnowledgeService:
    return KnowledgeService(KnowledgeRepository(session))


def test_exact_passage_is_found_and_cited(session):
    service = _service(session)
    service.add_document(make_pdf(["Apply lime when soil pH is below 6.", "Drain fields in spring."]), "Lime guide")

    answer = service.answer("Apply lime when soil pH is below 6.")
    assert answer.found is True
    assert answer.sources[0].document == "Lime guide"
    assert answer.sources[0].page == 1


def test_unrelated_question_is_refused_rather_than_guessed(session):
    service = _service(session)
    service.add_document(make_pdf(["Apply lime when soil pH is below 6."]), "Lime guide")

    answer = service.answer("What is the rainfall forecast for Mumbai next week?")
    assert answer.found is False
    assert answer.sources == []
    assert "does not contain" in answer.answer


def test_documents_are_listed_with_counts(session):
    service = _service(session)
    service.add_document(make_pdf(["First page.", "Second page."]), "Two pages")
    documents = service.list_documents()
    assert [(d.title, d.pages) for d in documents] == [("Two pages", 2)]


# --- Claude passage call (real request shape) ---------------------------

def test_passage_answer_sends_labelled_passages_with_thinking_off(monkeypatch):
    monkeypatch.setattr(settings, "mock_claude", False)
    sent = {}

    class FakeMessages:
        def create(self, **kwargs):
            sent.update(kwargs)
            return SimpleNamespace(
                content=[SimpleNamespace(type="text", text="Apply lime.")],
                stop_reason="end_turn",
                usage=SimpleNamespace(input_tokens=1, output_tokens=1),
            )

    monkeypatch.setattr(claude_client, "get_client", lambda: SimpleNamespace(messages=FakeMessages()))
    answer = claude_client.ask_with_passages("sys", "What now?", ["[1] (Lime guide, page 1) Apply lime."])

    assert answer == "Apply lime."
    assert sent["thinking"] == {"type": "disabled"}
    assert "[1] (Lime guide, page 1)" in sent["messages"][0]["content"]


# --- Routes -------------------------------------------------------------

def test_upload_list_and_ask_through_the_api(client):
    pdf = make_pdf(["Apply lime when soil pH is below 6."])
    upload = client.post(
        "/knowledge/documents",
        files={"pdf": ("lime.pdf", pdf, "application/pdf")},
        data={"title": "Lime guide"},
    )
    assert upload.status_code == 201
    assert upload.json()["title"] == "Lime guide"

    assert [d["title"] for d in client.get("/knowledge/documents").json()] == ["Lime guide"]

    found = client.post("/knowledge/ask", json={"question": "Apply lime when soil pH is below 6."})
    assert found.status_code == 200
    assert found.json()["found"] is True

    missing = client.post("/knowledge/ask", json={"question": "Weather forecast for Pune?"})
    assert missing.json()["found"] is False


def test_non_pdf_upload_is_rejected(client):
    response = client.post(
        "/knowledge/documents",
        files={"pdf": ("notes.pdf", b"plain text", "application/pdf")},
    )
    assert response.status_code == 422


def test_scanned_style_pdf_is_refused_with_422(client):
    response = client.post(
        "/knowledge/documents",
        files={"pdf": ("scan.pdf", make_pdf(["", ""]), "application/pdf")},
    )
    assert response.status_code == 422
    assert "No text" in response.json()["detail"]
