import json
from unittest.mock import Mock, patch

import pytest
from test_relevance import example

from app.generation.ollama_client import ModelInvalidOutput
from app.verification import relevance
from app.verification.relevance import (
    _comparison_schema,
    _decode_comparison,
    _span_options,
    apply_relevance_gate,
    select_relevant_claims,
)


def scenario():
    value = example()
    value.result.query = "Compare standard and international payment terms."
    # A third independently verified rule with a different condition.
    text = "International payment within 70 days with finance approval."
    claim = value.result.claims[1].model_copy(
        update={"text": text, "evidence_ids": ["E3"]}
    )
    citation = value.result.citations[1].model_copy(
        update={
            "evidence_id": "E3",
            "content": text,
            "end_offset": len(text),
        }
    )
    quote = (
        value.verification.assessments[1]
        .quotes[0]
        .model_copy(update={"evidence_id": "E3", "text": text})
    )
    assessment = value.verification.assessments[1].model_copy(
        update={"claim_index": 2, "quotes": [quote]}
    )
    value.result.claims.append(claim)
    value.result.citations.append(citation)
    value.verification.assessments.append(assessment)
    value.verification.claims_checked = 3
    value.verification.supported_claims = 3
    return value


def choices(value):
    return {
        f"C{i + 1}": _span_options(c.text) for i, c in enumerate(value.result.claims)
    }


def row(relation="direct", span="S1"):
    return {
        "relation": relation,
        "scope_matches": True,
        "attribute_matches": True,
        "span_id": span,
    }


def payload():
    return {
        "coverage": "complete",
        "claims": {
            "C1": row(),
            "C2": row(),
            "C3": row(),
        },
    }


def decode(value, body):
    return _decode_comparison(value, json.dumps(body), choices(value))


def test_comparison_retains_rules_and_conditions():
    value = scenario()
    decision = decode(value, payload())
    assert decision.claim_ids == ["C1", "C2", "C3"]
    result = relevance.apply_decision(value, decision)
    assert result.result.claims == value.result.claims
    assert result.result.citations == value.result.citations
    assert result.verification.assessments == value.verification.assessments
    assert "finance approval" in result.result.answer


def test_missing_scope_withholds_even_if_reviewer_says_complete():
    body = payload()
    body["claims"]["C2"] = row("unrelated", "S0")
    body["claims"]["C3"] = row("unrelated", "S0")
    assert decode(scenario(), body).status == "insufficient"


def test_scope_must_be_in_verified_quote():
    value = scenario()
    value.verification.assessments[0].quotes[0].text = "Payment is due."
    assert decode(value, payload()).status == "insufficient"


def test_semantic_incomplete_not_overridden():
    body = payload()
    body["coverage"] = "insufficient"
    assert decode(scenario(), body).status == "insufficient"


@pytest.mark.parametrize("variant", ["missing", "unknown", "span", "bool", "extra"])
def test_malformed_comparison_rejected(variant):
    body = payload()
    if variant == "missing":
        del body["claims"]["C2"]
    elif variant == "unknown":
        body["claims"]["C4"] = row()
    elif variant == "span":
        body["claims"]["C2"]["span_id"] = "S99"
    elif variant == "bool":
        body["claims"]["C2"]["scope_matches"] = "true"
    else:
        body["claims"]["C2"]["unexpected"] = "value"
    with pytest.raises(ModelInvalidOutput):
        decode(scenario(), body)


def test_duplicate_json_keys_rejected():
    raw = json.dumps(payload()).replace('"C1":', '"C1": {}, "C1":', 1)
    value = scenario()
    with pytest.raises(ModelInvalidOutput):
        _decode_comparison(value, raw, choices(value))


def response(body):
    reply = Mock()
    reply.json.return_value = {
        "done": True,
        "message": {"content": json.dumps(body)},
    }
    return reply


def test_fixed_schema_and_malformed_retry():
    value = scenario()
    bad = payload()
    del bad["claims"]["C2"]
    with patch.object(relevance.httpx, "Client") as client:
        post = client.return_value.__enter__.return_value.post
        post.side_effect = [response(bad), response(payload())]
        result = select_relevant_claims(value)
        wire = post.call_args.kwargs["json"]
    assert post.call_count == 2
    assert result.claim_ids == ["C1", "C2", "C3"]
    assert wire["format"] == _comparison_schema(choices(value))
    assert wire["model"] == relevance.RELEVANCE_MODEL


def test_no_retry_for_semantic_abstention():
    body = payload()
    body["coverage"] = "insufficient"
    with patch.object(relevance.httpx, "Client") as client:
        post = client.return_value.__enter__.return_value.post
        post.return_value = response(body)
        assert select_relevant_claims(scenario()).status == "insufficient"
    assert post.call_count == 1


def test_fail_closed_after_two_malformed_reviews():
    with patch.object(relevance.httpx, "Client") as client:
        post = client.return_value.__enter__.return_value.post
        post.return_value = response({})
        result = apply_relevance_gate(scenario())
    assert post.call_count == 2
    assert result.verification.reason == "invalid_relevance_selection"
    assert not result.result.claims and not result.result.citations
