from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.generation.models import AnswerResponse, DraftClaim, Evidence
from app.generation.ollama_client import ModelInvalidOutput
from app.main import core_app as app
from app.verification.models import Assessment, Quote, VerificationDraft
from app.verification.service import check_assessments, verify_answer

TEXT = "International suppliers receive payment within 45 days after approval."


def answer():
    return AnswerResponse(
        query="Payment terms",
        model="test",
        status="answered",
        verification_status="references_only",
        answer="45 days [E1]",
        claims=[DraftClaim(text="Payment is due within 45 days.", evidence_ids=["E1"])],
        citations=[
            Evidence(
                evidence_id="E1",
                chunk_id="chunk-1",
                document_id="document-1",
                content=TEXT,
                locator="section:1",
                page=None,
                heading=None,
                start_offset=0,
                end_offset=len(TEXT),
                sources=[],
            )
        ],
        retrieved_candidates=1,
        context_passages=1,
        retrieval_ms=1,
        reranking_ms=1,
        generation_ms=1,
    )


def draft(verdict="supported", quote=TEXT, evidence_id="E1", index=0):
    return VerificationDraft(
        assessments=[
            Assessment(
                claim_index=index,
                verdict=verdict,
                quotes=[Quote(evidence_id=evidence_id, text=quote)],
            )
        ]
    )


def test_support():
    result = check_assessments(answer(), draft())
    assert result.status == "model_supported"
    assert result.supported_claims == 1


@pytest.mark.parametrize("verdict", ["contradicted", "insufficient"])
def test_negative_verdict(verdict):
    assert check_assessments(answer(), draft(verdict)).status == "withheld"


@pytest.mark.parametrize("quote,eid", [("made up", "E1"), (TEXT, "E9"), (" ", "E1")])
def test_bad_quote(quote, eid):
    result = check_assessments(answer(), draft(quote=quote, evidence_id=eid))
    assert result.reason == "invalid_supporting_quote"


def test_missing_quote():
    result = draft()
    result.assessments[0].quotes = []
    assert check_assessments(answer(), result).reason == "missing_supporting_quote"


def test_numeric_guard():
    value = answer()
    value.claims[0].text = "Payment is due within 90 days."
    assert check_assessments(value, draft()).reason == "numeric_evidence_mismatch"


@pytest.mark.parametrize("indices", [[], [1], [0, 0]])
def test_invalid_coverage(indices):
    value = VerificationDraft(
        assessments=[draft(index=i).assessments[0] for i in indices]
    )
    assert check_assessments(answer(), value).reason == "invalid_assessment_coverage"


def test_withholds_entire_answer(monkeypatch):
    monkeypatch.setattr(
        "app.verification.service.judge_answer",
        Mock(return_value=draft("contradicted")),
    )
    value = verify_answer(answer())
    assert value.verification.status == "withheld"
    assert value.result.status == "insufficient_evidence"
    assert value.result.claims == []
    assert value.result.citations == []
    assert "45" not in value.result.answer


def test_no_evidence_skips_judge(monkeypatch):
    value = answer()
    value.status = "insufficient_evidence"
    value.claims = []
    value.citations = []
    value.answer = "Insufficient evidence"
    judge = Mock()
    monkeypatch.setattr("app.verification.service.judge_answer", judge)
    assert verify_answer(value).verification.status == "not_applicable"
    judge.assert_not_called()


def test_model_failure_no_answer(monkeypatch):
    monkeypatch.setattr(
        "app.api.verified_ask.verified_answer",
        Mock(side_effect=ModelInvalidOutput("private output")),
    )
    with TestClient(app) as client:
        response = client.post("/v1/ask/verified", json={"query": "Payment"})
    assert response.status_code == 502
    assert "private output" not in response.text


def test_verified_route(monkeypatch):
    from app.verification.relevance import RelevanceDecision

    monkeypatch.setattr(
        "app.verification.relevance.select_relevant_claims",
        Mock(return_value=RelevanceDecision(status="complete", claim_ids=["C1"])),
    )
    monkeypatch.setattr(
        "app.verification.service.answer_question", Mock(return_value=answer())
    )
    monkeypatch.setattr(
        "app.verification.service.judge_answer", Mock(return_value=draft())
    )
    with TestClient(app) as client:
        response = client.post("/v1/ask/verified", json={"query": "Payment"})
    assert response.status_code == 200
    assert response.json()["verification"]["status"] == "model_supported"
