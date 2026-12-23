"""Protocol PDF text extraction with PyMuPDF.

Works with modern PyMuPDF (import pymupdf) and older releases that only
expose the legacy `fitz` module.
"""

from __future__ import annotations

from pathlib import Path

try:
    import pymupdf
except ImportError:  # pragma: no cover - older PyMuPDF releases
    import fitz as pymupdf  # type: ignore[no-redef]

# Heuristic thresholds for detecting a text layer. Scanned PDFs without
# OCR typically yield almost no extractable characters per page.
MIN_TOTAL_CHARS = 1000
MIN_CHARS_PER_PAGE = 60


def extract_pdf(pdf_path: Path) -> dict:
    """Extract text from a PDF file.

    Returns a dict with:
      pages            - number of pages
      page_texts       - list of per-page extracted text
      text             - full text (pages joined by blank lines)
      chars            - total characters extracted
      chars_per_page   - average characters per page
      text_based       - True if a usable text layer was found (heuristic)
      error            - None or an error description
    """
    try:
        with pymupdf.open(pdf_path) as document:
            page_texts = [page.get_text("text") for page in document]
    except Exception as exc:  # noqa: BLE001
        return {
            "pages": 0, "page_texts": [], "text": "", "chars": 0,
            "chars_per_page": 0.0, "text_based": False, "error": repr(exc),
        }

    text = "\n\n".join(page_texts)
    chars = len(text)
    pages = len(page_texts)
    chars_per_page = chars / pages if pages else 0.0
    text_based = chars >= MIN_TOTAL_CHARS and chars_per_page >= MIN_CHARS_PER_PAGE
    return {
        "pages": pages,
        "page_texts": page_texts,
        "text": text,
        "chars": chars,
        "chars_per_page": round(chars_per_page, 1),
        "text_based": text_based,
        "error": None,
    }
