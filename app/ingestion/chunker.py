import hashlib
import re

from app.ingestion.models import (
    DocumentChunk,
    ParsedDocument,
)

CHUNKER_VERSION = "word-window-v1"


def chunk_document(
    document: ParsedDocument,
    chunk_size: int = 300,
    overlap: int = 50,
) -> list[DocumentChunk]:

    if chunk_size <= 0:
        raise ValueError("Chunk size must be positive")

    if not 0 <= overlap < chunk_size:
        raise ValueError("Overlap must be smaller than chunk size")

    chunks = []
    step = chunk_size - overlap

    for section in document.sections:
        words = list(re.finditer(r"\S+", section.text))

        for start in range(0, len(words), step):
            stop = min(
                start + chunk_size,
                len(words),
            )

            start_offset = words[start].start()
            end_offset = words[stop - 1].end()

            text = section.text[start_offset:end_offset]

            identity = (
                f"{document.document_id}:"
                f"{CHUNKER_VERSION}:"
                f"{section.locator}:"
                f"{start_offset}:"
                f"{end_offset}"
            )

            chunk_id = hashlib.sha256(identity.encode("utf-8")).hexdigest()

            chunks.append(
                DocumentChunk(
                    chunk_id=chunk_id,
                    document_id=document.document_id,
                    filename=document.filename,
                    chunk_index=len(chunks),
                    locator=section.locator,
                    text=text,
                    start_offset=start_offset,
                    end_offset=end_offset,
                    word_count=stop - start,
                    page=section.page,
                    heading=section.heading,
                )
            )

            if stop == len(words):
                break

    return chunks
