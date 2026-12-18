from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.generation.context import build_context
from app.generation.models import AnswerDraft, AnswerRequest, DraftClaim
from app.generation.ollama_client import (
    ModelInvalidOutput,
    ModelTimeout,
    ModelUnavailable,
)
from app.generation.service import answer_question, render_answer, resolve_citations
from app.main import core_app as app
from app.reranking.models import RerankedHit, RerankResponse
from app.retrieval.models import SourceReference


def make_hit(content="Payment is due within 45 days.", chunk_id="chunk-1"):
    return RerankedHit(
        rank=1,
        original_rank=1,
        chunk_id=chunk_id,
        document_id="document-1",
        content=content,
        locator="page:1",
        page=1,
        heading=None,
        start_offset=0,
        end_offset=len(content),
        score=0.03,
        retrieval_ranks={"dense": 1},
        rerank_score=8.0,
        sources=[
            SourceReference(source_key="demo/test", filename="policy.txt", version=1)
        ],
    )


def make_draft(evidence_id="E1"):
    return AnswerDraft(
        status="answered",
        claims=[
            DraftClaim(
                text="Payment is due within 45 days.", evidence_ids=[evidence_id]
            )
        ],
    )


def mock_retrieval(hits):
    return RerankResponse(
        query="Payment terms",
        model="test-reranker",
        mode="hybrid",
        candidate_count=len(hits),
        result_count=len(hits),
        retrieval_ms=1.0,
        reranking_ms=1.0,
        results=hits,
    )


def test_context_preserves_source():
    hit = make_hit()
    evidence = build_context([hit])[0]
    assert evidence.evidence_id == "E1"
    assert evidence.chunk_id == hit.chunk_id
    assert evidence.content == hit.content
    assert evidence.sources == hit.sources
    assert evidence.page == 1


def test_context_deduplicates():
    hit = make_hit()
    assert len(build_context([hit, hit])) == 1


def test_context_budget():
    assert build_context([make_hit("A" * 200)], char_budget=100) == []


def test_context_invalid_budget():
    with pytest.raises(ValueError):
        build_context([], char_budget=0)


def test_valid_citation():
    evidence = build_context([make_hit()])
    assert resolve_citations(make_draft(), evidence) == evidence


def test_fabricated_citation_rejected():
    with pytest.raises(ModelInvalidOutput):
        resolve_citations(make_draft("E999"), build_context([make_hit()]))


def test_claim_requires_citation():
    with pytest.raises(ValidationError):
        DraftClaim(text="Unsupported claim", evidence_ids=[])


def test_answer_requires_claim():
    with pytest.raises(ModelInvalidOutput):
        resolve_citations(AnswerDraft(status="answered", claims=[]), [])


def test_contradictory_abstention_rejected():
    draft = make_draft()
    draft.status = "insufficient_evidence"
    with pytest.raises(ModelInvalidOutput):
        resolve_citations(draft, [])


def test_render_answer():
    result = render_answer(make_draft())
    assert "45 days" in result and "[E1]" in result


def test_successful_answer(monkeypatch):
    monkeypatch.setattr(
        "app.generation.service.reranked_search",
        Mock(return_value=mock_retrieval([make_hit()])),
    )
    monkeypatch.setattr(
        "app.generation.service.generate_draft", Mock(return_value=make_draft())
    )
    result = answer_question(AnswerRequest(query="Payment terms"))
    assert result.status == "answered"
    assert result.verification_status == "references_only"
    assert len(result.citations) == 1
    assert "[E1]" in result.answer
    assert result.context_passages == 1


def test_empty_evidence_skips_llm(monkeypatch):
    monkeypatch.setattr(
        "app.generation.service.reranked_search", Mock(return_value=mock_retrieval([]))
    )
    generator = Mock()
    monkeypatch.setattr("app.generation.service.generate_draft", generator)
    result = answer_question(AnswerRequest(query="Unknown information"))
    assert result.status == "insufficient_evidence"
    assert result.citations == []
    assert result.generation_ms == 0
    generator.assert_not_called()


def test_model_abstention(monkeypatch):
    monkeypatch.setattr(
        "app.generation.service.reranked_search",
        Mock(return_value=mock_retrieval([make_hit()])),
    )
    monkeypatch.setattr(
        "app.generation.service.generate_draft",
        Mock(return_value=AnswerDraft(status="insufficient_evidence", claims=[])),
    )
    result = answer_question(AnswerRequest(query="Unknown information"))
    assert result.status == "insufficient_evidence"
    assert result.citations == []


@pytest.mark.parametrize(
    "error,status",
    [
        (ModelUnavailable("internal"), 503),
        (ModelTimeout("internal"), 504),
        (ModelInvalidOutput("internal"), 502),
    ],
)
def test_model_error_mapping(monkeypatch, error, status):
    monkeypatch.setattr("app.api.ask.answer_question", Mock(side_effect=error))
    with TestClient(app) as client:
        response = client.post("/v1/ask", json={"query": "Payment terms"})
    assert response.status_code == status
    assert "internal" not in response.text


def test_invalid_answer_request():
    with TestClient(app) as client:
        response = client.post("/v1/ask", json={"query": ""})
    assert response.status_code == 422
