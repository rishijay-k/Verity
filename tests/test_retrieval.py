from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from qdrant_client import models

from app.indexing.service import point_id
from app.main import core_app as app
from app.retrieval.fusion import reciprocal_rank_fusion
from app.retrieval.models import SearchResponse
from app.retrieval.vector_search import (
    active_document_filter,
    retrieve_candidates,
)


def test_rrf_rewards_shared_results():
    results = reciprocal_rank_fusion(
        {
            "dense": ["A", "B", "C"],
            "sparse": ["B", "D", "A"],
        }
    )

    assert results[0].chunk_id == "B"
    assert results[0].score == pytest.approx(1 / 62 + 1 / 61)


def test_rrf_deduplication():
    results = reciprocal_rank_fusion(
        {
            "dense": ["A", "A", "B"],
            "sparse": ["A"],
        }
    )

    assert len(results) == 2

    assert results[0].score == pytest.approx(2 / 61)


def test_rrf_empty_results():
    assert reciprocal_rank_fusion({}) == []


def test_rrf_invalid_constant():
    with pytest.raises(ValueError):
        reciprocal_rank_fusion({}, k=0)


def test_rrf_deterministic_ties():
    results = reciprocal_rank_fusion(
        {
            "dense": ["B"],
            "sparse": ["A"],
        }
    )

    assert [item.chunk_id for item in results] == ["A", "B"]


def test_active_document_filter():
    condition = active_document_filter(["document-2", "document-1", "document-1"])

    assert condition.must[0].key == "document_id"

    assert condition.must[0].match.any == [
        "document-1",
        "document-2",
    ]


def test_empty_active_documents():
    client = Mock()

    assert (
        retrieve_candidates(
            client,
            [0.1],
            "dense",
            [],
        )
        == []
    )

    client.query_points.assert_not_called()


def test_empty_sparse_query():
    client = Mock()

    vector = models.SparseVector(
        indices=[],
        values=[],
    )

    assert (
        retrieve_candidates(
            client,
            vector,
            "bm25",
            ["doc-1"],
        )
        == []
    )

    client.query_points.assert_not_called()


def test_invalid_vector_payload_rejected():
    client = Mock()

    client.query_points.return_value = SimpleNamespace(
        points=[
            SimpleNamespace(
                id=point_id("valid"),
                payload={"chunk_id": "valid"},
            ),
            SimpleNamespace(
                id=point_id("different"),
                payload={"chunk_id": "invalid"},
            ),
            SimpleNamespace(
                id=point_id("missing"),
                payload={},
            ),
        ]
    )

    results = retrieve_candidates(
        client,
        [0.1],
        "dense",
        ["doc-1"],
    )

    assert results == ["valid"]


@pytest.mark.parametrize(
    "payload",
    [
        {"query": ""},
        {"query": "   "},
        {"query": "test", "limit": 0},
        {"query": "test", "limit": 51},
        {"query": "test", "mode": "invalid"},
    ],
)
def test_search_validation(payload):
    with TestClient(app) as client:
        response = client.post(
            "/v1/search",
            json=payload,
        )

    assert response.status_code == 422


def test_search_endpoint(monkeypatch):
    def fake_search(request):
        return SearchResponse(
            query=request.query,
            mode=request.mode,
            result_count=0,
            results=[],
        )

    monkeypatch.setattr(
        "app.api.search.search",
        fake_search,
    )

    with TestClient(app) as client:
        response = client.post(
            "/v1/search",
            json={
                "query": "supplier payment",
                "mode": "hybrid",
            },
        )

    assert response.status_code == 200
    assert response.json()["mode"] == "hybrid"
    assert response.json()["result_count"] == 0
