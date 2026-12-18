from threading import Lock

import psycopg
from psycopg.rows import dict_row

from app.core.config import DATABASE_URL
from app.indexing.config import (
    DENSE_VECTOR,
    SPARSE_VECTOR,
)
from app.indexing.embeddings import EmbeddingEngine
from app.indexing.vector_store import create_client
from app.retrieval.fusion import reciprocal_rank_fusion
from app.retrieval.models import (
    SearchHit,
    SearchRequest,
    SearchResponse,
)
from app.retrieval.repository import (
    active_versions,
    load_chunks,
)
from app.retrieval.vector_search import (
    retrieve_candidates,
)

ENGINE = EmbeddingEngine()
MODEL_LOCK = Lock()

CANDIDATE_LIMIT = 50


def search(
    request: SearchRequest,
) -> SearchResponse:

    results = []

    with psycopg.connect(
        DATABASE_URL,
        row_factory=dict_row,
    ) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")

        active = active_versions(
            conn,
            request.source_key,
        )

        if not active:
            return SearchResponse(
                query=request.query,
                mode=request.mode,
                result_count=0,
                results=[],
            )

        document_ids = list(active)
        rankings = {}

        client = create_client()

        try:
            if request.mode in ("dense", "hybrid"):
                with MODEL_LOCK:
                    dense = ENGINE.dense_query(request.query)

                rankings["dense"] = retrieve_candidates(
                    client,
                    dense,
                    DENSE_VECTOR,
                    document_ids,
                    CANDIDATE_LIMIT,
                )

            if request.mode in ("sparse", "hybrid"):
                with MODEL_LOCK:
                    sparse = ENGINE.sparse_query(request.query)

                rankings["sparse"] = retrieve_candidates(
                    client,
                    sparse,
                    SPARSE_VECTOR,
                    document_ids,
                    CANDIDATE_LIMIT,
                )

        finally:
            client.close()

        fused = reciprocal_rank_fusion(rankings)

        evidence = load_chunks(
            conn,
            [item.chunk_id for item in fused],
        )

        for candidate in fused:
            row = evidence.get(candidate.chunk_id)

            if row is None:
                continue

            sources = active.get(row["document_id"])

            if not sources:
                continue

            results.append(
                SearchHit(
                    rank=len(results) + 1,
                    score=candidate.score,
                    retrieval_ranks=(candidate.retrieval_ranks),
                    sources=sources,
                    **row,
                )
            )

            if len(results) == request.limit:
                break

    return SearchResponse(
        query=request.query,
        mode=request.mode,
        result_count=len(results),
        results=results,
    )
