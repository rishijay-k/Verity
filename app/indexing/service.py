import math
from uuid import NAMESPACE_URL, uuid5

from qdrant_client import QdrantClient, models

from app.indexing.config import (
    COLLECTION,
    DENSE_DIMENSIONS,
    DENSE_VECTOR,
    SPARSE_VECTOR,
)
from app.indexing.embeddings import EmbeddingEngine
from app.indexing.repository import (
    ChunkRecord,
    read_chunk_batches,
)
from app.indexing.vector_store import ensure_collection


def point_id(chunk_id: str) -> str:
    return str(
        uuid5(
            NAMESPACE_URL,
            f"verity:chunk:v1:{chunk_id}",
        )
    )


def build_points(
    records: list[ChunkRecord],
    dense_vectors: list[list[float]],
    sparse_vectors: list[models.SparseVector],
) -> list[models.PointStruct]:

    if not (len(records) == len(dense_vectors) == len(sparse_vectors)):
        raise ValueError("Embedding batch size mismatch")

    points = []

    for record, dense, sparse in zip(
        records,
        dense_vectors,
        sparse_vectors,
        strict=True,
    ):
        if len(dense) != DENSE_DIMENSIONS:
            raise ValueError("Invalid dense vector dimensions")

        if not all(math.isfinite(v) for v in dense):
            raise ValueError("Invalid dense vector values")

        if len(sparse.indices) != len(sparse.values):
            raise ValueError("Invalid sparse vector")

        if not all(math.isfinite(v) for v in sparse.values):
            raise ValueError("Invalid sparse vector values")

        vectors = {DENSE_VECTOR: dense}

        if sparse.indices:
            vectors[SPARSE_VECTOR] = sparse

        payload = {
            "chunk_id": record.chunk_id,
            "document_id": record.document_id,
            "chunk_index": record.chunk_index,
            "locator": record.locator,
            "page": record.page,
            "heading": record.heading,
            "start_offset": record.start_offset,
            "end_offset": record.end_offset,
        }

        points.append(
            models.PointStruct(
                id=point_id(record.chunk_id),
                vector=vectors,
                payload=payload,
            )
        )

    return points


def index_batch(
    client: QdrantClient,
    engine: EmbeddingEngine,
    records: list[ChunkRecord],
) -> int:

    if not records:
        return 0

    texts = [record.content for record in records]

    points = build_points(
        records,
        engine.dense_documents(texts),
        engine.sparse_documents(texts),
    )

    client.upsert(
        collection_name=COLLECTION,
        points=points,
        wait=True,
    )

    return len(points)


def index_all(
    client: QdrantClient,
    engine: EmbeddingEngine,
) -> int:

    ensure_collection(client)

    indexed = 0

    for batch in read_chunk_batches():
        indexed += index_batch(client, engine, batch)

        print(f"Chunks processed: {indexed}")

    return indexed
