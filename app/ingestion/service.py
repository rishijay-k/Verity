from pathlib import Path

from app.ingestion.chunker import chunk_document
from app.ingestion.models import (
    DocumentChunk,
    ParsedDocument,
)
from app.ingestion.parser import parse_document


def ingest_document(
    path: str | Path,
    chunk_size: int = 300,
    overlap: int = 50,
) -> tuple[ParsedDocument, list[DocumentChunk]]:

    document = parse_document(path)

    chunks = chunk_document(
        document,
        chunk_size=chunk_size,
        overlap=overlap,
    )

    return document, chunks
