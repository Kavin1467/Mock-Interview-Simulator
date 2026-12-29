"""Document parsers for PDF (PyMuPDF), DOCX (python-docx), TXT, and Markdown."""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass, field


class DocumentParseError(ValueError):
    """Raised when a document is corrupted, encrypted, empty, or unsupported."""


@dataclass
class ParsedSegment:
    label: str
    text: str


@dataclass
class ParsedDocument:
    segments: list[ParsedSegment] = field(default_factory=list)
    page_count: int | None = None
    word_count: int = 0
    char_count: int = 0

    @property
    def full_text(self) -> str:
        return "\n\n".join(seg.text for seg in self.segments if seg.text.strip())


def _normalize_whitespace(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _parse_pdf(content: bytes) -> ParsedDocument:
    if not content.startswith(b"%PDF"):
        raise DocumentParseError("File is not a valid PDF document (missing %PDF header).")

    try:
        import pymupdf
    except ImportError as exc:
        raise DocumentParseError("PyMuPDF (pymupdf) is not installed on the sidecar.") from exc

    try:
        doc = pymupdf.open(stream=content, filetype="pdf")
    except Exception as exc:
        raise DocumentParseError(f"Could not open PDF (file may be corrupted): {exc}") from exc

    try:
        if doc.is_encrypted or doc.needs_pass:
            raise DocumentParseError(
                "This PDF is password-protected. Please upload an unlocked copy."
            )

        segments: list[ParsedSegment] = []
        for idx in range(len(doc)):
            page = doc[idx]
            raw = page.get_text("text") or ""
            cleaned = _normalize_whitespace(raw)
            if cleaned:
                segments.append(ParsedSegment(label=f"Page {idx + 1}", text=cleaned))

        page_count = len(doc)
    finally:
        doc.close()

    if not segments:
        raise DocumentParseError(
            "No extractable text found in this PDF. It may be a scanned image PDF without OCR."
        )

    full = "\n\n".join(s.text for s in segments)
    return ParsedDocument(
        segments=segments,
        page_count=page_count,
        word_count=len(full.split()),
        char_count=len(full),
    )


def _parse_docx(content: bytes) -> ParsedDocument:
    if not zipfile.is_zipfile(io.BytesIO(content)):
        raise DocumentParseError(
            "File is not a valid .docx archive (it may be corrupted or a legacy .doc file)."
        )

    try:
        from docx import Document as DocxDocument
    except ImportError as exc:
        raise DocumentParseError("python-docx is not installed on the sidecar.") from exc

    try:
        doc = DocxDocument(io.BytesIO(content))
    except Exception as exc:
        raise DocumentParseError(f"Could not parse .docx file: {exc}") from exc

    segments: list[ParsedSegment] = []
    current_label = "Document"
    buffer: list[str] = []

    def _flush() -> None:
        text = _normalize_whitespace("\n".join(buffer))
        buffer.clear()
        if text:
            segments.append(ParsedSegment(label=current_label, text=text))

    for para in doc.paragraphs:
        txt = para.text.strip()
        if not txt:
            continue
        style_name = (para.style.name or "").lower() if para.style else ""
        if style_name.startswith("heading") or style_name == "title":
            _flush()
            current_label = txt[:64]
            buffer.append(txt)
        else:
            buffer.append(txt)

    # Also capture table content (common in resumes & project reports)
    for table in doc.tables:
        rows_text: list[str] = []
        for row in table.rows:
            cells = [cell.text.strip().replace("\n", " ") for cell in row.cells if cell.text.strip()]
            if cells:
                rows_text.append(" | ".join(dict.fromkeys(cells)))
        if rows_text:
            buffer.append("\n".join(rows_text))

    _flush()

    if not segments:
        raise DocumentParseError("No extractable text found in this .docx document.")

    full = "\n\n".join(s.text for s in segments)
    return ParsedDocument(
        segments=segments,
        page_count=None,
        word_count=len(full.split()),
        char_count=len(full),
    )


def _parse_text_or_markdown(content: bytes, is_markdown: bool) -> ParsedDocument:
    try:
        decoded = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        decoded = content.decode("latin-1", errors="replace")

    normalized = _normalize_whitespace(decoded)
    if not normalized:
        raise DocumentParseError("The uploaded text file contains no readable text.")

    segments: list[ParsedSegment] = []
    if is_markdown:
        current_label = "Overview"
        buffer: list[str] = []
        for line in normalized.splitlines():
            heading_match = re.match(r"^(#{1,4})\s+(.+)$", line.strip())
            if heading_match:
                if buffer:
                    block = _normalize_whitespace("\n".join(buffer))
                    if block:
                        segments.append(ParsedSegment(label=current_label, text=block))
                    buffer.clear()
                current_label = heading_match.group(2).strip()[:64]
                buffer.append(line.strip())
            else:
                buffer.append(line)
        if buffer:
            block = _normalize_whitespace("\n".join(buffer))
            if block:
                segments.append(ParsedSegment(label=current_label, text=block))
    else:
        segments.append(ParsedSegment(label="Full Text", text=normalized))

    return ParsedDocument(
        segments=segments,
        page_count=1,
        word_count=len(normalized.split()),
        char_count=len(normalized),
    )


def parse_document_bytes(file_ext: str, content: bytes) -> ParsedDocument:
    """Dispatch document parsing by normalized lowercase extension."""
    ext = file_ext.lower()
    if ext == ".pdf":
        return _parse_pdf(content)
    if ext == ".docx":
        return _parse_docx(content)
    if ext == ".md":
        return _parse_text_or_markdown(content, is_markdown=True)
    if ext == ".txt":
        return _parse_text_or_markdown(content, is_markdown=False)
    raise DocumentParseError(f"Unsupported file extension: '{ext}'.")
