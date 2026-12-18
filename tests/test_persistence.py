from uuid import uuid4

import psycopg
import pytest

from app.core.config import DATABASE_URL
from app.ingestion.repository import store_document
from app.ingestion.service import ingest_document


@pytest.fixture
def conn():
    connection = psycopg.connect(DATABASE_URL)

    try:
        yield connection
    finally:
        connection.rollback()
        connection.close()


@pytest.fixture
def source_key():
    return f"test:{uuid4()}"


@pytest.fixture
def sample(tmp_path):
    path = tmp_path / "policy.txt"
    path.write_text(f"Payment within 30 days. {uuid4()}")
    return path


def test_persistent_ingestion(
    conn,
    source_key,
    sample,
):
    document, chunks = ingest_document(sample)

    result = store_document(conn, document, chunks, source_key)

    assert result["status"] == "ingested"
    assert result["version"] == 1

    count = conn.execute(
        """
        SELECT COUNT(*)
        FROM verity.chunks
        WHERE document_id = %s
        """,
        (document.document_id,),
    ).fetchone()[0]

    assert count == len(chunks)


def test_idempotent_ingestion(
    conn,
    source_key,
    sample,
):
    document, chunks = ingest_document(sample)

    first = store_document(conn, document, chunks, source_key)

    second = store_document(conn, document, chunks, source_key)

    assert second["status"] == "duplicate"
    assert second["version"] == 1
    assert first["document_id"] == second["document_id"]
    assert first["chunks"] == second["chunks"]


def test_content_reuse(
    conn,
    source_key,
    sample,
):
    document, chunks = ingest_document(sample)

    store_document(conn, document, chunks, source_key)

    result = store_document(
        conn,
        document,
        chunks,
        f"{source_key}:alias",
    )

    assert result["status"] == "content_reused"
    assert result["version"] == 1


def test_document_versioning(
    conn,
    source_key,
    sample,
):
    original = sample.read_text()

    document, chunks = ingest_document(sample)

    first = store_document(conn, document, chunks, source_key)

    sample.write_text(original + " Updated policy.")

    document, chunks = ingest_document(sample)

    second = store_document(conn, document, chunks, source_key)

    assert first["version"] == 1
    assert second["version"] == 2
    assert first["document_id"] != second["document_id"]

    sample.write_text(original)

    document, chunks = ingest_document(sample)

    third = store_document(conn, document, chunks, source_key)

    assert third["version"] == 3
    assert third["status"] == "content_reused"
    assert third["document_id"] == first["document_id"]


def test_ingestion_audit(
    conn,
    source_key,
    sample,
):
    document, chunks = ingest_document(sample)

    store_document(conn, document, chunks, source_key)

    store_document(conn, document, chunks, source_key)

    rows = conn.execute(
        """
        SELECT status
        FROM verity.ingestion_events
        WHERE source_key = %s
        ORDER BY event_id
        """,
        (source_key,),
    ).fetchall()

    assert rows == [
        ("ingested",),
        ("duplicate",),
    ]


def test_transaction_rollback(
    conn,
    source_key,
    sample,
):
    document, chunks = ingest_document(sample)

    conn.execute("SELECT 1")

    with pytest.raises(RuntimeError):
        with conn.transaction():
            store_document(conn, document, chunks, source_key)

            raise RuntimeError("Simulated failure")

    source = conn.execute(
        """
        SELECT source_key
        FROM verity.sources
        WHERE source_key = %s
        """,
        (source_key,),
    ).fetchone()

    stored = conn.execute(
        """
        SELECT document_id
        FROM verity.documents
        WHERE document_id = %s
        """,
        (document.document_id,),
    ).fetchone()

    assert source is None
    assert stored is None
