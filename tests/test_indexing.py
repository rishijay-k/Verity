from unittest.mock import Mock
from uuid import UUID

import pytest
from qdrant_client import models

from app.indexing.config import DENSE_DIMENSIONS
from app.indexing.repository import (
    ChunkRecord,
    read_chunk_batches,
)
from app.indexing.service import (
    build_points,
    index_batch,
    point_id,
)


@pytest.fixture
def record():
    return ChunkRecord(
        chunk_id="test-chunk-001",
        document_id="test-document-001",
        chunk_index=0,
        content="Supplier payment within 30 days",
        locator="page:1",
        page=1,
        heading=None,
        start_offset=0,
        end_offset=31,
    )


@pytest.fixture
def dense():
    return [0.1] * DENSE_DIMENSIONS


@pytest.fixture
def sparse():
    return models.SparseVector(
        indices=[1, 9, 23],
        values=[0.2, 0.5, 0.3],
    )


def test_stable_point_identity():
    first = point_id("chunk-1")
    second = point_id("chunk-1")

    assert first == second
    assert first != point_id("chunk-2")

    UUID(first)


def test_build_points(record, dense, sparse):
    points = build_points([record], [dense], [sparse])

    assert len(points) == 1

    point = points[0]

    assert point.id == point_id(record.chunk_id)
    assert len(point.vector["dense"]) == 384
    assert point.vector["bm25"] == sparse
    assert point.payload["document_id"] == (record.document_id)
    assert point.payload["page"] == 1


def test_embedding_batch_mismatch(record, sparse):
    with pytest.raises(ValueError):
        build_points([record], [], [sparse])


def test_invalid_dense_dimensions(record, sparse):
    with pytest.raises(ValueError):
        build_points([record], [[0.1]], [sparse])


def test_invalid_dense_values(record, dense, sparse):
    dense[0] = float("nan")

    with pytest.raises(ValueError):
        build_points([record], [dense], [sparse])


def test_empty_sparse_vector(record, dense):
    sparse = models.SparseVector(
        indices=[],
        values=[],
    )

    point = build_points([record], [dense], [sparse])[0]

    assert "dense" in point.vector
    assert "bm25" not in point.vector


def test_empty_batch():
    client = Mock()
    engine = Mock()

    assert index_batch(client, engine, []) == 0

    client.upsert.assert_not_called()


def test_batch_upsert(record, dense, sparse):
    client = Mock()
    engine = Mock()

    engine.dense_documents.return_value = [dense]
    engine.sparse_documents.return_value = [sparse]

    count = index_batch(client, engine, [record])

    assert count == 1

    client.upsert.assert_called_once()

    kwargs = client.upsert.call_args.kwargs

    assert kwargs["wait"] is True
    assert len(kwargs["points"]) == 1


def test_invalid_batch_size():
    with pytest.raises(ValueError):
        list(read_chunk_batches(0))
