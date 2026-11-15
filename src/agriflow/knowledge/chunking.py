"""Split documents into passages, keeping the page each passage came from.

A passage is the unit we embed, search and cite. Passages stay within a page so that a
citation can always point to one page. Neighbouring passages overlap a little, so a fact
split across a boundary is still found.

CCA and RAG topics: chunk size trades precision against context, and overlap protects
facts that straddle a boundary.
"""

import io
from dataclasses import dataclass

from pypdf import PdfReader

from agriflow.config import settings
from agriflow.services.errors import BusinessRuleError

OVERLAP_CHARS = 100


@dataclass(frozen=True)
class Passage:
    page: int
    position: int
    text: str


def split_text(text: str, max_chars: int, overlap: int = OVERLAP_CHARS) -> list[str]:
    """Cut text into pieces of at most max_chars, preferring to break at whitespace."""
    cleaned = " ".join(text.split())
    if not cleaned:
        return []
    if len(cleaned) <= max_chars:
        return [cleaned]

    pieces: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(start + max_chars, len(cleaned))
        if end < len(cleaned):
            space = cleaned.rfind(" ", start + max_chars // 2, end)
            if space != -1:
                end = space
        pieces.append(cleaned[start:end].strip())
        if end >= len(cleaned):
            break
        start = max(end - overlap, start + 1)
    return [p for p in pieces if p]


def passages_from_pages(pages: list[str], max_chars: int | None = None) -> list[Passage]:
    """pages[0] is page 1. Empty pages produce no passages."""
    size = max_chars or settings.chunk_chars
    passages: list[Passage] = []
    for page_number, page_text in enumerate(pages, start=1):
        for position, piece in enumerate(split_text(page_text, size)):
            passages.append(Passage(page=page_number, position=position, text=piece))
    return passages


def passages_from_pdf(pdf_bytes: bytes) -> list[Passage]:
    """Read the text layer of a PDF. A scanned PDF has no text layer, so nothing is found."""
    try:
        reader = PdfReader(io.BytesIO(pdf_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
    except Exception as exc:  # pypdf raises several error types for damaged files
        raise BusinessRuleError("The PDF could not be read. Check that the file is not damaged.") from exc

    passages = passages_from_pages(pages)
    if not passages:
        raise BusinessRuleError(
            "No text was found in this PDF. Scanned documents need OCR before they can be searched."
        )
    return passages
