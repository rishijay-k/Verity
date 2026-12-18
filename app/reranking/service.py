import math
from time import perf_counter

from app.reranking.config import RERANKER_MODEL
from app.reranking.engine import RerankingEngine
from app.reranking.models import (
    RerankedHit,
    RerankRequest,
    RerankResponse,
)
from app.retrieval.models import (
    SearchHit,
    SearchRequest,
)
from app.retrieval.service import search

ENGINE = RerankingEngine()


def rerank_hits(
    hits: list[SearchHit],
    scores: list[float],
    limit: int,
) -> list[RerankedHit]:

    if limit <= 0:
        raise ValueError("Limit must be positive")

    if len(hits) != len(scores):
        raise ValueError("Score count mismatch")

    if not all(math.isfinite(score) for score in scores):
        raise ValueError("Invalid reranking score")

    pairs = list(zip(hits, scores, strict=True))

    pairs.sort(
        key=lambda pair: (
            -pair[1],
            pair[0].rank,
            pair[0].chunk_id,
        )
    )

    return [
        RerankedHit(
            **hit.model_dump(exclude={"rank"}),
            rank=rank,
            original_rank=hit.rank,
            rerank_score=score,
        )
        for rank, (hit, score) in enumerate(pairs[:limit], start=1)
    ]


def reranked_search(
    request: RerankRequest,
) -> RerankResponse:

    started = perf_counter()

    initial = search(
        SearchRequest(
            query=request.query,
            mode=request.mode,
            limit=request.candidate_limit,
            source_key=request.source_key,
        )
    )

    retrieved_at = perf_counter()

    hits = initial.results

    scores = (
        ENGINE.score(
            request.query,
            [hit.content for hit in hits],
        )
        if hits
        else []
    )

    results = rerank_hits(
        hits,
        scores,
        request.limit,
    )

    finished = perf_counter()

    return RerankResponse(
        query=request.query,
        model=RERANKER_MODEL,
        mode=request.mode,
        candidate_count=len(hits),
        result_count=len(results),
        retrieval_ms=round((retrieved_at - started) * 1000, 3),
        reranking_ms=round((finished - retrieved_at) * 1000, 3),
        results=results,
    )
