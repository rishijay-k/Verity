from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.main import core_app as app
from app.reranking.engine import RerankingEngine
from app.reranking.models import RerankRequest
from app.reranking.service import (
    rerank_hits,
    reranked_search,
)
from app.retrieval.models import (
    SearchHit,
    SearchResponse,
    SourceReference,
)


def make_hit(rank: int, content: str) -> SearchHit:
    return SearchHit(
        rank=rank,
        chunk_id=f"chunk-{rank}",
        document_id=f"doc-{rank}",
        content=content,
        locator="section:1",
        page=None,
        heading=None,
        start_offset=0,
        end_offset=len(content),
        score=1 / (60 + rank),
        retrieval_ranks={"dense": rank},
        sources=[
            SourceReference(
                source_key=f"source-{rank}",
                filename=f"document-{rank}.txt",
                version=1,
            )
        ],
    )


def test_reranking_reorders_candidates():
    hits = [
        make_hit(1, "Travel policy"),
        make_hit(2, "Supplier payment terms"),
        make_hit(3, "Security policy"),
    ]

    results = rerank_hits(hits, [-3.0, 8.0, -5.0], 2)

    assert results[0].original_rank == 2
    assert results[0].rank == 1
    assert results[0].rerank_score == 8.0
    assert len(results) == 2


def test_ties_preserve_original_rank():
    hits = [
        make_hit(1, "First passage"),
        make_hit(2, "Second passage"),
    ]

    results = rerank_hits(hits, [2.0, 2.0], 2)

    assert [hit.original_rank for hit in results] == [1, 2]


def test_source_metadata_preserved():
    hit = make_hit(1, "Original evidence")

    result = rerank_hits([hit], [5.0], 1)[0]

    assert result.sources == hit.sources
    assert result.content == hit.content
    assert result.chunk_id == hit.chunk_id
    assert result.score == hit.score
    assert result.start_offset == hit.start_offset


def test_empty_candidates():
    assert rerank_hits([], [], 5) == []


def test_score_count_mismatch():
    with pytest.raises(ValueError):
        rerank_hits(
            [make_hit(1, "Evidence")],
            [],
            1,
        )


@pytest.mark.parametrize(
    "score",
    [float("nan"), float("inf"), float("-inf")],
)
def test_non_finite_scores(score):
    with pytest.raises(ValueError):
        rerank_hits(
            [make_hit(1, "Evidence")],
            [score],
            1,
        )


def test_empty_model_input_does_not_load_model():
    engine = RerankingEngine()

    assert engine.score("question", []) == []
    assert "model" not in engine.__dict__


def test_engine_score_validation():
    engine = RerankingEngine()
    model = Mock()

    model.rerank.return_value = [float("nan")]
    engine.__dict__["model"] = model

    with pytest.raises(RuntimeError):
        engine.score("question", ["document"])


def test_engine_score_count_validation():
    engine = RerankingEngine()
    model = Mock()

    model.rerank.return_value = []
    engine.__dict__["model"] = model

    with pytest.raises(RuntimeError):
        engine.score("question", ["document"])


def test_reranked_search(monkeypatch):
    hits = [
        make_hit(1, "Travel"),
        make_hit(2, "Payment"),
    ]

    retrieval = Mock(
        return_value=SearchResponse(
            query="payment",
            mode="hybrid",
            result_count=2,
            results=hits,
        )
    )

    engine = Mock()
    engine.score.return_value = [-3.0, 8.0]

    monkeypatch.setattr(
        "app.reranking.service.search",
        retrieval,
    )

    monkeypatch.setattr(
        "app.reranking.service.ENGINE",
        engine,
    )

    result = reranked_search(
        RerankRequest(
            query="payment",
            candidate_limit=10,
            limit=1,
            source_key="demo/test",
        )
    )

    assert result.candidate_count == 2
    assert result.result_count == 1
    assert result.results[0].original_rank == 2

    request = retrieval.call_args.args[0]

    assert request.limit == 10
    assert request.source_key == "demo/test"


def test_empty_search_skips_reranker(monkeypatch):
    retrieval = Mock(
        return_value=SearchResponse(
            query="payment",
            mode="hybrid",
            result_count=0,
            results=[],
        )
    )

    engine = Mock()

    monkeypatch.setattr(
        "app.reranking.service.search",
        retrieval,
    )

    monkeypatch.setattr(
        "app.reranking.service.ENGINE",
        engine,
    )

    response = reranked_search(RerankRequest(query="payment"))

    assert response.results == []

    engine.score.assert_not_called()


@pytest.mark.parametrize(
    "payload",
    [
        {"query": ""},
        {"query": "payment", "limit": 0},
        {"query": "payment", "limit": 21},
        {"query": "payment", "candidate_limit": 51},
        {
            "query": "payment",
            "limit": 10,
            "candidate_limit": 5,
        },
    ],
)
def test_invalid_api_requests(payload):
    with TestClient(app) as client:
        response = client.post(
            "/v1/search/rerank",
            json=payload,
        )

    assert response.status_code == 422
