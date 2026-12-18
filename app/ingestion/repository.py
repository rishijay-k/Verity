from dataclasses import asdict

from psycopg import Connection
from psycopg.types.json import Jsonb

from app.ingestion.models import (
    DocumentChunk,
    ParsedDocument,
)


def store_document(
    conn: Connection,
    document: ParsedDocument,
    chunks: list[DocumentChunk],
    source_key: str,
) -> dict:

    source_key = source_key.strip()

    if not source_key or len(source_key) > 512:
        raise ValueError("Invalid source key")

    if not chunks:
        raise ValueError("Document has no chunks")

    if any(chunk.document_id != document.document_id for chunk in chunks):
        raise ValueError("Chunk document mismatch")

    conn.execute(
        """
        INSERT INTO verity.sources (source_key)
        VALUES (%s)
        ON CONFLICT DO NOTHING
        """,
        (source_key,),
    )

    conn.execute(
        """
        SELECT source_key
        FROM verity.sources
        WHERE source_key = %s
        FOR UPDATE
        """,
        (source_key,),
    ).fetchone()

    current = conn.execute(
        """
        SELECT version, document_id
        FROM verity.document_versions
        WHERE source_key = %s
        ORDER BY version DESC
        LIMIT 1
        """,
        (source_key,),
    ).fetchone()

    if current and current[1] == document.document_id:
        status = "duplicate"
        version = current[0]

    else:
        inserted = conn.execute(
            """
            INSERT INTO verity.documents (
                document_id,
                filename,
                file_type,
                size_bytes,
                sections,
                warnings
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT DO NOTHING
            RETURNING document_id
            """,
            (
                document.document_id,
                document.filename,
                document.file_type,
                document.size_bytes,
                Jsonb([asdict(section) for section in document.sections]),
                Jsonb(list(document.warnings)),
            ),
        ).fetchone()

        if inserted:
            with conn.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO verity.chunks (
                        chunk_id,
                        document_id,
                        chunk_index,
                        locator,
                        content,
                        start_offset,
                        end_offset,
                        word_count,
                        page,
                        heading
                    )
                    VALUES (
                        %s, %s, %s, %s, %s,
                        %s, %s, %s, %s, %s
                    )
                    """,
                    [
                        (
                            chunk.chunk_id,
                            chunk.document_id,
                            chunk.chunk_index,
                            chunk.locator,
                            chunk.text,
                            chunk.start_offset,
                            chunk.end_offset,
                            chunk.word_count,
                            chunk.page,
                            chunk.heading,
                        )
                        for chunk in chunks
                    ],
                )

            status = "ingested"

        else:
            status = "content_reused"

        version = current[0] + 1 if current else 1

        conn.execute(
            """
            INSERT INTO verity.document_versions (
                source_key,
                version,
                document_id,
                filename
            )
            VALUES (%s, %s, %s, %s)
            """,
            (
                source_key,
                version,
                document.document_id,
                document.filename,
            ),
        )

    conn.execute(
        """
        INSERT INTO verity.ingestion_events (
            source_key,
            document_id,
            status
        )
        VALUES (%s, %s, %s)
        """,
        (source_key, document.document_id, status),
    )

    count = conn.execute(
        """
        SELECT COUNT(*)
        FROM verity.chunks
        WHERE document_id = %s
        """,
        (document.document_id,),
    ).fetchone()[0]

    return {
        "status": status,
        "source_key": source_key,
        "document_id": document.document_id,
        "version": version,
        "chunks": count,
    }
