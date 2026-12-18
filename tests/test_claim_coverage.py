import json
from unittest.mock import Mock

import httpx
import pytest

from app.generation.models import AnswerResponse, DraftClaim, Evidence
from app.generation.ollama_client import ModelInvalidOutput, ModelTimeout
from app.verification import judge
from app.verification.models import Quote
from app.verification.service import verify_answer

FIRST = "International suppliers receive payment within 45 days after approval."
SECOND = "The supplier agreement reference is VERITYINV2049."


def make_answer():
    claims = []
    citations = []
    for index, text in enumerate([FIRST, SECOND], start=1):
        key = f"E{index}"
        claims.append(DraftClaim(text=text, evidence_ids=[key]))
        citations.append(
            Evidence(
                evidence_id=key,
                chunk_id=f"chunk-{index}",
                document_id=f"document-{index}",
                content=text,
                locator="section:1",
                page=None,
                heading=None,
                start_offset=0,
                end_offset=len(text),
                sources=[],
            )
        )
    return AnswerResponse(
        query="Payment and reference",
        model="test",
        status="answered",
        verification_status="references_only",
        answer=f"{FIRST} [E1]\n{SECOND} [E2]",
        claims=claims,
        citations=citations,
        retrieved_candidates=2,
        context_passages=2,
        retrieval_ms=1,
        reranking_ms=1,
        generation_ms=1,
    )


def supported(key, text):
    return judge.ClaimDecision(
        verdict="supported", quotes=[Quote(evidence_id=key, text=text)]
    )


def test_server_assigns_both_indexes_and_scopes_evidence(monkeypatch):
    mock = Mock(side_effect=[supported("E1", FIRST), supported("E2", SECOND)])
    monkeypatch.setattr(judge, "_judge_claim", mock)
    draft = judge.judge_answer(make_answer())
    assert [item.claim_index for item in draft.assessments] == [0, 1]
    assert mock.call_count == 2
    assert [call.args[2][0].evidence_id for call in mock.call_args_list] == ["E1", "E2"]
    assert all(len(call.args[2]) == 1 for call in mock.call_args_list)


def test_two_supported_claims_released(monkeypatch):
    monkeypatch.setattr(
        judge,
        "_judge_claim",
        Mock(
            side_effect=[
                supported("E1", FIRST),
                supported("E2", SECOND),
            ]
        ),
    )
    result = verify_answer(make_answer())
    assert result.verification.status == "model_supported"
    assert result.verification.supported_claims == 2
    assert len(result.result.citations) == 2


def test_negative_verdict_not_retried_and_answer_withheld(monkeypatch):
    mock = Mock(
        side_effect=[
            supported("E1", FIRST),
            judge.ClaimDecision(
                verdict="insufficient",
                quotes=[],
            ),
        ]
    )
    monkeypatch.setattr(judge, "_judge_claim", mock)
    result = verify_answer(make_answer())
    assert mock.call_count == 2
    assert result.verification.status == "withheld"
    assert result.result.claims == []
    assert result.result.citations == []


def test_fabricated_quote_still_rejected(monkeypatch):
    monkeypatch.setattr(
        judge,
        "_judge_claim",
        Mock(
            side_effect=[
                supported("E1", "Invented text"),
                supported("E2", SECOND),
            ]
        ),
    )
    result = verify_answer(make_answer())
    assert result.verification.reason == "invalid_supporting_quote"
    assert result.result.status == "insufficient_evidence"


def test_malformed_output_retried_once(monkeypatch):
    mock = Mock(
        side_effect=[
            ModelInvalidOutput("bad"),
            supported("E1", FIRST),
            supported("E2", SECOND),
        ]
    )
    monkeypatch.setattr(judge, "_judge_claim", mock)
    result = verify_answer(make_answer())
    assert mock.call_count == 3
    assert result.verification.status == "model_supported"


def test_repeated_malformed_output_fails_closed(monkeypatch):
    mock = Mock(side_effect=ModelInvalidOutput("bad"))
    monkeypatch.setattr(judge, "_judge_claim", mock)
    with pytest.raises(ModelInvalidOutput):
        verify_answer(make_answer())
    assert mock.call_count == 2


def test_timeout_not_retried(monkeypatch):
    mock = Mock(side_effect=ModelTimeout("timeout"))
    monkeypatch.setattr(judge, "_judge_claim", mock)
    with pytest.raises(ModelTimeout):
        verify_answer(make_answer())
    assert mock.call_count == 1


def test_wire_schema_does_not_delegate_indexes(monkeypatch):
    value = make_answer()
    decision = judge.ExcerptDecision(verdict="supported", excerpt_ids=["S1"])
    response = httpx.Response(
        200,
        request=httpx.Request("POST", "http://127.0.0.1:11434/api/chat"),
        json={"done": True, "message": {"content": decision.model_dump_json()}},
    )
    http = Mock()
    http.__enter__ = Mock(return_value=http)
    http.__exit__ = Mock(return_value=False)
    http.post.return_value = response
    monkeypatch.setattr(judge.httpx, "Client", Mock(return_value=http))
    result = judge._judge_claim(value.query, value.claims[0], value.citations[:1])
    assert result == supported("E1", FIRST)
    payload = http.post.call_args.kwargs["json"]
    assert set(payload["format"]["properties"]) == {"verdict", "excerpt_ids"}
    content = json.loads(payload["messages"][1]["content"])
    assert len(content["excerpts"]) == 1
    assert "claim_index" not in content["claim"]
