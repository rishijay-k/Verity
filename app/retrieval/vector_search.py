from qdrant_client import QdrantClient, models

from app.indexing.config import COLLECTION
from app.indexing.service import point_id


def active_document_filter(
    document_ids: list[str],
) -> models.Filter:

    if not document_ids:
        raise ValueError("Active document IDs required")

    return models.Filter(
        must=[
            models.FieldCondition(
                key="document_id",
                match=models.MatchAny(
                    any=sorted(set(document_ids)),
                ),
            )
        ]
    )


def retrieve_candidates(
    client: QdrantClient,
    query_vector: list[float] | models.SparseVector,
    vector_name: str,
    document_ids: list[str],
    limit: int = 50,
) -> list[str]:

    if not document_ids:
        return []

    if isinstance(query_vector, models.SparseVector) and not query_vector.indices:
        return []

    response = client.query_points(
        collection_name=COLLECTION,
        query=query_vector,
        using=vector_name,
        query_filter=active_document_filter(document_ids),
        limit=limit,
        with_payload=["chunk_id"],
        with_vectors=False,
    )

    candidates = []

    for point in response.points:
        payload = point.payload or {}
        chunk_id = payload.get("chunk_id")

        if (
            isinstance(chunk_id, str)
            and chunk_id
            and str(point.id) == point_id(chunk_id)
        ):
            candidates.append(chunk_id)

    return list(dict.fromkeys(candidates))
