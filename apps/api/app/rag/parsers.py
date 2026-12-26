"""Safe server-side file validation and text extraction (PDF, DOCX, PPTX, TXT, Markdown)."""

from __future__ import annotations

import hashlib
import io
import re
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import dataclass

from docx import Document as DocxDocument
from pypdf import PdfReader

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".pptx", ".txt", ".md"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "text/plain",
    "text/markdown",
}

EXTRACTOR_VERSION = "studynest-extractor-v2"
MAX_PDF_PAGES = 500
MAX_UNCOMPRESSED_ARCHIVE_BYTES = 100 * 1024 * 1024


class DocumentParseError(Exception):
    """Sanitized permanent parsing/validation failure."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class ExtractedPage:
    page_no: int
    section_path: str | None
    text: str
    sha256: str


@dataclass(frozen=True)
class ExtractionResult:
    detected_mime: str
    extraction_format: str
    extractor_version: str
    pages: list[ExtractedPage]


def _validate_zip_limits(zf: zipfile.ZipFile) -> None:
    total_uncompressed = sum(info.file_size for info in zf.infolist())
    if total_uncompressed > MAX_UNCOMPRESSED_ARCHIVE_BYTES:
        raise DocumentParseError(
            "ARCHIVE_TOO_LARGE",
            "Document exceeds safe uncompressed size limits.",
        )


def detect_and_validate_mime(filename: str, data: bytes, declared_mime: str) -> str:
    """Verify actual content signature rather than trusting client-declared MIME alone."""
    if not data:
        raise DocumentParseError("EMPTY_FILE", "Uploaded file is empty.")

    lower_name = filename.lower()
    if lower_name.endswith(".pdf"):
        if not data.startswith(b"%PDF-"):
            raise DocumentParseError(
                "MIME_MISMATCH",
                "File content does not match a valid PDF header.",
            )
        return "application/pdf"

    if lower_name.endswith(".docx"):
        if not data.startswith(b"PK\x03\x04"):
            raise DocumentParseError(
                "MIME_MISMATCH",
                "File content does not match a valid DOCX container.",
            )
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                if "word/document.xml" not in set(zf.namelist()):
                    raise DocumentParseError(
                        "UNSUPPORTED_ARCHIVE",
                        "Archive is not a valid DOCX document.",
                    )
                _validate_zip_limits(zf)
        except zipfile.BadZipFile as exc:
            raise DocumentParseError("CORRUPT_FILE", "DOCX file is corrupted.") from exc
        return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

    if lower_name.endswith(".pptx"):
        if not data.startswith(b"PK\x03\x04"):
            raise DocumentParseError(
                "MIME_MISMATCH",
                "File content does not match a valid PPTX presentation.",
            )
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as zf:
                names = zf.namelist()
                if not any(n.startswith("ppt/slides/slide") and n.endswith(".xml") for n in names):
                    raise DocumentParseError(
                        "UNSUPPORTED_ARCHIVE",
                        "Archive is not a valid PPTX presentation.",
                    )
                _validate_zip_limits(zf)
        except zipfile.BadZipFile as exc:
            raise DocumentParseError("CORRUPT_FILE", "PPTX file is corrupted.") from exc
        return "application/vnd.openxmlformats-officedocument.presentationml.presentation"

    if lower_name.endswith(".txt") or lower_name.endswith(".md"):
        if b"\x00" in data[:4096]:
            raise DocumentParseError(
                "BINARY_IN_TEXT",
                "Binary content detected in a text/markdown upload.",
            )
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise DocumentParseError(
                "INVALID_TEXT_ENCODING",
                "Text files must be valid UTF-8.",
            ) from exc
        if lower_name.endswith(".md") or declared_mime == "text/markdown":
            return "text/markdown"
        return "text/plain"

    raise DocumentParseError(
        "UNSUPPORTED_FORMAT",
        "Unsupported file format. Allowed formats: PDF (text), DOCX, PPTX, TXT, and Markdown.",
    )


def extract_document_text(filename: str, data: bytes, declared_mime: str) -> ExtractionResult:
    """Safely extract ordered text and page/slide/section metadata."""
    detected_mime = detect_and_validate_mime(filename, data, declared_mime)

    if detected_mime == "application/pdf":
        return _extract_pdf(data)
    if detected_mime == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        return _extract_docx(data)
    if detected_mime == "application/vnd.openxmlformats-officedocument.presentationml.presentation":
        return _extract_pptx(data)
    return _extract_plain_text(data, detected_mime)


def _extract_pdf(data: bytes) -> ExtractionResult:
    try:
        reader = PdfReader(io.BytesIO(data))
    except Exception as exc:
        raise DocumentParseError("CORRUPT_PDF", "Unable to parse PDF file.") from exc

    if reader.is_encrypted:
        raise DocumentParseError(
            "ENCRYPTED_PDF",
            "Password-protected or encrypted PDFs are not supported.",
        )

    if len(reader.pages) > MAX_PDF_PAGES:
        raise DocumentParseError(
            "PAGE_LIMIT_EXCEEDED",
            f"PDF exceeds maximum supported page count ({MAX_PDF_PAGES}).",
        )

    pages: list[ExtractedPage] = []
    for idx, page in enumerate(reader.pages, start=1):
        raw_text = page.extract_text() or ""
        normalized = "\n".join(line.strip() for line in raw_text.splitlines() if line.strip())
        if normalized:
            pages.append(
                ExtractedPage(
                    page_no=idx,
                    section_path=f"Page {idx}",
                    text=normalized,
                    sha256=hashlib.sha256(normalized.encode("utf-8")).hexdigest(),
                )
            )

    if not pages:
        raise DocumentParseError(
            "NO_EXTRACTABLE_TEXT",
            "No extractable text found in PDF. Scanned/image-only PDFs require OCR.",
        )

    return ExtractionResult(
        detected_mime="application/pdf",
        extraction_format="pdf_text",
        extractor_version=EXTRACTOR_VERSION,
        pages=pages,
    )


def _extract_docx(data: bytes) -> ExtractionResult:
    try:
        doc = DocxDocument(io.BytesIO(data))
    except Exception as exc:
        raise DocumentParseError("CORRUPT_DOCX", "Unable to parse DOCX document.") from exc

    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text and p.text.strip()]
    joined = "\n\n".join(paragraphs).strip()
    if not joined:
        raise DocumentParseError("NO_EXTRACTABLE_TEXT", "DOCX file contains no extractable text.")

    page = ExtractedPage(
        page_no=1,
        section_path="Document",
        text=joined,
        sha256=hashlib.sha256(joined.encode("utf-8")).hexdigest(),
    )
    return ExtractionResult(
        detected_mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        extraction_format="docx_paragraphs",
        extractor_version=EXTRACTOR_VERSION,
        pages=[page],
    )


def _extract_pptx(data: bytes) -> ExtractionResult:
    """Safely extract slide-by-slide text from PPTX XML without external macros."""
    pages: list[ExtractedPage] = []
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as zf:
            _validate_zip_limits(zf)
            slide_names = [
                n for n in zf.namelist() if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)
            ]
            slide_names.sort(key=lambda n: int(re.findall(r"\d+", n)[-1]))
            for idx, slide_name in enumerate(slide_names, start=1):
                xml_bytes = zf.read(slide_name)
                root = ET.fromstring(xml_bytes)
                texts = [
                    elem.text.strip()
                    for elem in root.iter()
                    if elem.tag.endswith("}t") and elem.text and elem.text.strip()
                ]
                joined = "\n".join(texts).strip()
                if joined:
                    pages.append(
                        ExtractedPage(
                            page_no=idx,
                            section_path=f"Slide {idx}",
                            text=joined,
                            sha256=hashlib.sha256(joined.encode("utf-8")).hexdigest(),
                        )
                    )
    except DocumentParseError:
        raise
    except Exception as exc:
        raise DocumentParseError("CORRUPT_PPTX", "Unable to parse PPTX presentation.") from exc

    if not pages:
        raise DocumentParseError("NO_EXTRACTABLE_TEXT", "PPTX presentation contains no extractable text.")

    return ExtractionResult(
        detected_mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        extraction_format="pptx_slides",
        extractor_version=EXTRACTOR_VERSION,
        pages=pages,
    )


def _extract_plain_text(data: bytes, detected_mime: str) -> ExtractionResult:
    text = data.decode("utf-8").strip()
    if not text:
        raise DocumentParseError("NO_EXTRACTABLE_TEXT", "Text document is empty.")

    page = ExtractedPage(
        page_no=1,
        section_path="Document",
        text=text,
        sha256=hashlib.sha256(text.encode("utf-8")).hexdigest(),
    )
    return ExtractionResult(
        detected_mime=detected_mime,
        extraction_format="utf8_text",
        extractor_version=EXTRACTOR_VERSION,
        pages=[page],
    )
