"""PyMuPDF-based text extraction for digitally readable PDFs only."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

import fitz  # PyMuPDF

EXTRACTOR_NAME = "pymupdf_text"
EXTRACTOR_VERSION = "1.25.5"

PDF_MAGIC = b"%PDF-"


class PdfValidationError(ValueError):
    """Raised when uploaded bytes are not an acceptable readable PDF."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ExtractedPage:
    page_number: int
    page_text: str
    character_count: int
    page_sha256: str


@dataclass(frozen=True)
class PdfExtractionResult:
    pages: list[ExtractedPage]
    page_count: int
    total_character_count: int
    extracted_text_sha256: str


def normalise_text(text: str) -> str:
    """Normalise line endings to \\n without rewriting content via LLM."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def validate_pdf_magic(data: bytes) -> None:
    if not data.startswith(PDF_MAGIC):
        raise PdfValidationError("not_pdf", "Uploaded content is not a PDF (magic bytes)")


def extract_pdf_text(data: bytes, *, max_pages: int) -> PdfExtractionResult:
    validate_pdf_magic(data)
    try:
        document = fitz.open(stream=data, filetype="pdf")
    except Exception as exc:  # noqa: BLE001 — PyMuPDF raises varied errors
        raise PdfValidationError("malformed_pdf", "PDF could not be opened") from exc

    try:
        if document.needs_pass or document.is_encrypted:
            raise PdfValidationError("encrypted_pdf", "Encrypted PDFs are not supported")
        if document.page_count == 0:
            raise PdfValidationError("empty_pdf", "PDF has no pages")
        if document.page_count > max_pages:
            raise PdfValidationError(
                "too_many_pages",
                f"PDF exceeds maximum page count ({max_pages})",
            )

        pages: list[ExtractedPage] = []
        for index in range(document.page_count):
            page = document.load_page(index)
            raw = page.get_text("text")
            text = normalise_text(raw)
            pages.append(
                ExtractedPage(
                    page_number=index + 1,
                    page_text=text,
                    character_count=len(text),
                    page_sha256=sha256_text(text),
                )
            )

        total_chars = sum(page.character_count for page in pages)
        if total_chars == 0 or all(not page.page_text.strip() for page in pages):
            raise PdfValidationError(
                "no_extractable_text",
                "No extractable text (scanned PDFs / OCR are unsupported)",
            )

        joined = "\n\n".join(page.page_text for page in pages)
        return PdfExtractionResult(
            pages=pages,
            page_count=len(pages),
            total_character_count=total_chars,
            extracted_text_sha256=sha256_text(joined),
        )
    finally:
        document.close()


def find_span(page_text: str, matched: str) -> tuple[int, int] | None:
    """Return character start/end offsets for the first exact match."""
    index = page_text.find(matched)
    if index < 0:
        # Fallback: collapse whitespace for fragile layout differences.
        compact_page = re.sub(r"\s+", " ", page_text)
        compact_match = re.sub(r"\s+", " ", matched)
        index = compact_page.find(compact_match)
        if index < 0:
            return None
        return index, index + len(compact_match)
    return index, index + len(matched)
