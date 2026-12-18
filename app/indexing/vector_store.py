from qdrant_client import QdrantClient, models

from app.core.config import QDRANT_URL
from app.indexing.config import (
    COLLECTION,
    DENSE_DIMENSIONS,
    DENSE_VECTOR,
    SPARSE_VECTOR,
)


def create_client() -> QdrantClient:
    return QdrantClient(
        url=QDRANT_URL,
        timeout=30,
    )


def ensure_collection(
    client: QdrantClient,
) -> None:

    if not client.collection_exists(COLLECTION):
        client.create_collection(
            collection_name=COLLECTION,
            vectors_config={
                DENSE_VECTOR: models.VectorParams(
                    size=DENSE_DIMENSIONS,
                    distance=models.Distance.COSINE,
                )
            },
            sparse_vectors_config={
                SPARSE_VECTOR: models.SparseVectorParams(
                    modifier=models.Modifier.IDF,
                )
            },
        )

    info = client.get_collection(COLLECTION)
    params = info.config.params

    dense = params.vectors
    sparse = params.sparse_vectors or {}

    if not isinstance(dense, dict):
        raise RuntimeError("Named dense vector configuration required")

    config = dense.get(DENSE_VECTOR)

    if (
        config is None
        or config.size != DENSE_DIMENSIONS
        or config.distance != models.Distance.COSINE
    ):
        raise RuntimeError("Incompatible dense vector configuration")

    config_sparse = sparse.get(SPARSE_VECTOR)

    if config_sparse is None or config_sparse.modifier != models.Modifier.IDF:
        raise RuntimeError("Incompatible sparse vector configuration")
