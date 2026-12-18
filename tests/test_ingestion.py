import hashlib

import pytest
from docx import Document
from pypdf import PdfWriter

from app.ingestion.chunker import chunk_document
from app.ingestion.parser import (
    DocumentValidationError,
    parse_document,
)
from app.ingestion.service import ingest_document


@pytest.mark.parametrize("extension", [".txt", ".md"])
def test_parse_text(tmp_path, extension):
    path = tmp_path / f"policy{extension}"
    path.write_text(
        "Supplier payment terms are 30 days.",
        encoding="utf-8",
    )

    result = parse_document(path)

    assert result.filename == path.name
    assert result.sections[0].text.startswith("Supplier")


def test_content_hash(tmp_path):
    path = tmp_path / "policy.txt"
    content = b"Enterprise policy"
    path.write_bytes(content)

    result = parse_document(path)

    assert result.document_id == (hashlib.sha256(content).hexdigest())


def test_duplicate_content_identity(tmp_path):
    first = tmp_path / "first.txt"
    second = tmp_path / "second.txt"

    first.write_text("Identical content")
    second.write_text("Identical content")

    assert parse_document(first).document_id == parse_document(second).document_id


def test_modified_content_identity(tmp_path):
    path = tmp_path / "policy.txt"
    path.write_text("Version one")

    first = parse_document(path)

    path.write_text("Version two")
    second = parse_document(path)

    assert first.document_id != second.document_id


def test_docx_sections_and_tables(tmp_path):
    path = tmp_path / "policy.docx"

    doc = Document()
    doc.add_heading("Payment Policy", level=1)
    doc.add_paragraph("Payment within 30 days")

    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Region"
    table.cell(0, 1).text = "Europe"

    doc.add_heading("Exceptions", level=1)
    doc.add_paragraph("Approval is required")
    doc.save(path)

    result = parse_document(path)

    assert len(result.sections) == 2
    assert result.sections[0].heading == ("Payment Policy")
    assert "Region | Europe" in result.sections[0].text
    assert result.sections[1].heading == "Exceptions"


def test_empty_pdf(tmp_path):
    path = tmp_path / "blank.pdf"

    writer = PdfWriter()
    writer.add_blank_page(width=200, height=200)

    with path.open("wb") as stream:
        writer.write(stream)

    with pytest.raises(DocumentValidationError):
        parse_document(path)


def test_unsupported_file(tmp_path):
    path = tmp_path / "invalid.exe"
    path.write_bytes(b"invalid")

    with pytest.raises(DocumentValidationError):
        parse_document(path)


def test_empty_file(tmp_path):
    path = tmp_path / "empty.txt"
    path.write_bytes(b"")

    with pytest.raises(DocumentValidationError):
        parse_document(path)


def test_whitespace_document(tmp_path):
    path = tmp_path / "blank.txt"
    path.write_text(" \n ")

    with pytest.raises(DocumentValidationError):
        parse_document(path)


def test_file_size_limit(tmp_path):
    path = tmp_path / "large.txt"
    path.write_bytes(b"x" * 100)

    with pytest.raises(DocumentValidationError):
        parse_document(path, max_file_bytes=10)


def test_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        parse_document(tmp_path / "missing.txt")


def test_invalid_encoding(tmp_path):
    path = tmp_path / "invalid.txt"
    path.write_bytes(b"\xff\xfe")

    with pytest.raises(DocumentValidationError):
        parse_document(path)


def test_chunk_overlap(tmp_path):
    path = tmp_path / "sample.txt"

    path.write_text(" ".join(f"word{i}" for i in range(100)))

    document = parse_document(path)

    chunks = chunk_document(
        document,
        chunk_size=30,
        overlap=10,
    )

    assert len(chunks) == 5

    assert chunks[0].text.split()[-10:] == chunks[1].text.split()[:10]


def test_chunk_source_offsets(tmp_path):
    path = tmp_path / "sample.txt"
    path.write_text("one two three four five six")

    document, chunks = ingest_document(
        path,
        chunk_size=3,
        overlap=1,
    )

    source = document.sections[0].text

    for chunk in chunks:
        assert chunk.text == source[chunk.start_offset : chunk.end_offset]


def test_deterministic_chunk_ids(tmp_path):
    path = tmp_path / "sample.txt"
    path.write_text("Verity evidence engine")

    document = parse_document(path)

    first = chunk_document(document)
    second = chunk_document(document)

    assert first == second
    assert first[0].chunk_id == second[0].chunk_id


def test_short_document(tmp_path):
    path = tmp_path / "short.txt"
    path.write_text("Short policy")

    _, chunks = ingest_document(path)

    assert len(chunks) == 1
    assert chunks[0].word_count == 2


@pytest.mark.parametrize(
    "size,overlap",
    [(0, 0), (10, 10), (10, -1)],
)
def test_invalid_chunk_configuration(
    tmp_path,
    size,
    overlap,
):
    path = tmp_path / "sample.txt"
    path.write_text("Document content")

    document = parse_document(path)

    with pytest.raises(ValueError):
        chunk_document(
            document,
            chunk_size=size,
            overlap=overlap,
        )
