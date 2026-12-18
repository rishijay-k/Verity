from unittest.mock import Mock

import pytest

from app.generation.models import AnswerResponse, DraftClaim, Evidence
from app.generation.ollama_client import ModelInvalidOutput
from app.verification.models import (
    Assessment,
    Quote,
    VerificationReport,
    VerifiedAnswer,
)
from app.verification.relevance import (
    RelevanceDecision,
    apply_decision,
    apply_relevance_gate,
)


def example():
    texts = ["Standard payment within 30 days.", "International payment in 45 days."]
    claims = []
    citations = []
    assessments = []
    for i, text in enumerate(texts):
        key = f"E{i + 1}"
        claims.append(DraftClaim(text=text, evidence_ids=[key]))
        citations.append(
            Evidence(
                evidence_id=key,
                chunk_id=key,
                document_id=key,
                content=text,
                locator="section:1",
                page=None,
                heading=None,
                start_offset=0,
                end_offset=len(text),
                sources=[],
            )
        )
        assessments.append(
            Assessment(
                claim_index=i,
                verdict="supported",
                quotes=[Quote(evidence_id=key, text=text)],
            )
        )
    return VerifiedAnswer(
        result=AnswerResponse(
            query="What are standard payment terms?",
            model="test",
            status="answered",
            verification_status="references_only",
            answer="draft",
            claims=claims,
            citations=citations,
            retrieved_candidates=2,
            context_passages=2,
            retrieval_ms=1,
            reranking_ms=1,
            generation_ms=1,
        ),
        verification=VerificationReport(
            status="model_supported",
            claims_checked=2,
            supported_claims=2,
            assessments=assessments,
        ),
    )


def test_remove_irrelevant_claim_and_citation():
    original = example()
    value = apply_decision(
        original, RelevanceDecision(status="complete", claim_ids=["C1"])
    )
    assert value.result.claims == original.result.claims[:1]
    assert value.result.citations == original.result.citations[:1]
    assert "45" not in value.result.answer
    assert value.verification.supported_claims == 1
    assert value.verification.assessments == original.verification.assessments[:1]


def test_reindex_assessments_and_preserve_quote():
    original = example()
    value = apply_decision(
        original, RelevanceDecision(status="complete", claim_ids=["C2"])
    )
    assert value.verification.assessments[0].claim_index == 0
    assert (
        value.verification.assessments[0].quotes
        == original.verification.assessments[1].quotes
    )
    assert "[E2]" in value.result.answer
    assert len(original.result.claims) == 2


def test_multi_part_retains_all_claims():
    value = apply_decision(
        example(), RelevanceDecision(status="complete", claim_ids=["C2", "C1"])
    )
    assert value.verification.supported_claims == 2
    assert [a.claim_index for a in value.verification.assessments] == [0, 1]
    assert value.result.claims[0].evidence_ids == ["E1"]


@pytest.mark.parametrize("ids", [[], ["C9"], ["C1", "C1"]])
def test_invalid_selection_withholds(ids):
    value = apply_decision(
        example(), RelevanceDecision(status="complete", claim_ids=ids)
    )
    assert value.result.status == "insufficient_evidence"
    assert not value.result.claims and not value.result.citations
    assert not value.verification.assessments
    assert value.verification.reason == "invalid_relevance_selection"


def test_non_answer_withheld():
    value = apply_decision(
        example(), RelevanceDecision(status="insufficient", claim_ids=[])
    )
    assert value.verification.reason == "answer_not_relevant_or_incomplete"
    assert value.result.status == "insufficient_evidence"
    assert not value.result.claims and not value.result.citations


def test_previous_withholding_not_overridden(monkeypatch):
    value = apply_decision(
        example(), RelevanceDecision(status="insufficient", claim_ids=[])
    )
    judge = Mock()
    monkeypatch.setattr("app.verification.relevance.select_relevant_claims", judge)
    assert apply_relevance_gate(value) == value
    judge.assert_not_called()


def test_invalid_model_output_fail_closed(monkeypatch):
    monkeypatch.setattr(
        "app.verification.relevance.select_relevant_claims",
        Mock(side_effect=ModelInvalidOutput("bad output")),
    )
    value = apply_relevance_gate(example())
    assert value.verification.status == "withheld"
    assert not value.result.claims and not value.result.citations


def test_gate_rebuilds_answer(monkeypatch):
    monkeypatch.setattr(
        "app.verification.relevance.select_relevant_claims",
        Mock(return_value=RelevanceDecision(status="complete", claim_ids=["C1"])),
    )
    value = apply_relevance_gate(example())
    assert value.result.answer == "Standard payment within 30 days. [E1]"
    assert value.verification.verification_ms >= 0
