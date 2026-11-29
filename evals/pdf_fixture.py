"""Builds a small PDF with known text, so evaluation answers can be checked exactly."""

from pathlib import Path


def make_pdf(pages: list[str]) -> bytes:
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
        stream = f"BT /F1 10 Tf 20 100 Td ({escape(text)}) Tj ET"
        objects[page_id] = (
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 200] /Contents {content_id} 0 R "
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


FIXTURE_PAGES = [
    (
        "Soil test report. Field PHN10. Soil pH 6.2. Olsen phosphorus 48 ppm. Potassium 439 ppm. "
        "Recommendation: no lime is needed at this pH."
    ),
    (
        "Field 5342. Soil pH 8.2. Olsen phosphorus 33 ppm. Potassium 129 ppm. "
        "No fertilizer recommendation is given for this field."
    ),
]


if __name__ == "__main__":
    out = Path(__file__).parent / "fixtures" / "soil_report_fixture.pdf"
    out.write_bytes(make_pdf(FIXTURE_PAGES))
    print("wrote", out, out.stat().st_size, "bytes")
