import hashlib
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader

from app.ingestion.models import (
    ParsedDocument,
    SourceSection,
)

SUPPORTED_TYPES = {
    ".pdf",
    ".docx",
    ".txt",
    ".md",
}

MAX_FILE_BYTES = 25 * 1024 * 1024


class DocumentValidationError(ValueError):
    pass


def parse_pdf(
    content: bytes,
) -> tuple[list[SourceSection], list[str]]:
    reader = PdfReader(BytesIO(content))

    if reader.is_encrypted:
        raise DocumentValidationError("Encrypted PDFs are not supported")

    sections = []
    warnings = []

    for number, page in enumerate(reader.pages, start=1):
        text = (page.extract_text() or "").strip()

        if not text:
            warnings.append(f"Page {number} has no extractable text")
            continue

        sections.append(
            SourceSection(
                locator=f"page:{number}",
                text=text,
                page=number,
            )
        )

    return sections, warnings


def parse_docx(content: bytes) -> list[SourceSection]:
    document = Document(BytesIO(content))

    sections = []
    buffer = []
    heading = None

    def flush():
        if not buffer:
            return

        text = "\n".join(buffer).strip()

        if text:
            sections.append(
                SourceSection(
                    locator=f"section:{len(sections) + 1}",
                    text=text,
                    heading=heading,
                )
            )

        buffer.clear()

    for block in document.iter_inner_content():
        if isinstance(block, Paragraph):
            text = block.text.strip()

            if not text:
                continue

            style = block.style.name if block.style else ""

            if style.startswith("Heading"):
                flush()
                heading = text

            buffer.append(text)

        elif isinstance(block, Table):
            for row in block.rows:
                cells = [cell.text.strip() for cell in row.cells]

                if any(cells):
                    buffer.append(" | ".join(cells))

    flush()

    return sections


def parse_document(
    path: str | Path,
    max_file_bytes: int = MAX_FILE_BYTES,
) -> ParsedDocument:
    source = Path(path)
    suffix = source.suffix.lower()

    if max_file_bytes <= 0:
        raise ValueError("Invalid file size limit")

    if suffix not in SUPPORTED_TYPES:
        raise DocumentValidationError(f"Unsupported file type: {suffix}")

    if not source.is_file():
        raise FileNotFoundError(source)

    with source.open("rb") as stream:
        content = stream.read(max_file_bytes + 1)

    if len(content) > max_file_bytes:
        raise DocumentValidationError("Document exceeds maximum file size")

    if not content:
        raise DocumentValidationError("Document is empty")

    document_id = hashlib.sha256(content).hexdigest()

    warnings = []

    if suffix == ".pdf":
        sections, warnings = parse_pdf(content)

    elif suffix == ".docx":
        sections = parse_docx(content)

    else:
        try:
            text = content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise DocumentValidationError("Document must use UTF-8 encoding") from exc

        sections = [
            SourceSection(
                locator="section:1",
                text=text,
            )
        ]

    sections = [section for section in sections if section.text.strip()]

    if not sections:
        raise DocumentValidationError("No extractable document text")

    return ParsedDocument(
        document_id=document_id,
        filename=source.name,
        file_type=suffix.lstrip("."),
        size_bytes=len(content),
        sections=tuple(sections),
        warnings=tuple(warnings),
    )
