from unittest.mock import Mock, patch

import pytest
from test_relevance import example

from app.generation.ollama_client import ModelInvalidOutput
from app.verification import relevance
from app.verification.relevance import (
    AnswerabilityReview,
    ClaimRelevance,
    review_to_decision,
)


def item(key, relation, span="", scope=True, attribute=True):
    return ClaimRelevance(
        claim_id=key,
        relation=relation,
        scope_matches=scope,
        attribute_matches=attribute,
        answer_span=span,
    )


def review(*items, coverage="complete"):
    return AnswerabilityReview(
        requested_information="requested rule",
        assessments=list(items),
        coverage=coverage,
    )


def test_direct_and_unrelated():
    decision = review_to_decision(
        example(),
        review(
            item("C1", "direct", "30 days"),
            item("C2", "unrelated", scope=False),
        ),
    )
    assert decision.status == "complete"
    assert decision.claim_ids == ["C1"]


def test_no_direct_answer():
    decision = review_to_decision(
        example(),
        review(
            item("C1", "unrelated", attribute=False),
            item("C2", "unrelated", attribute=False),
        ),
    )
    assert decision.status == "insufficient"
    assert not decision.claim_ids


@pytest.mark.parametrize("scope,attribute", [(False, True), (True, False)])
def test_mismatched_direct_answer(scope, attribute):
    decision = review_to_decision(
        example(),
        review(
            item("C1", "direct", "30 days", scope, attribute),
            item("C2", "unrelated"),
        ),
    )
    assert decision.status == "insufficient"


def test_incomplete_multi_part():
    decision = review_to_decision(
        example(),
        review(
            item("C1", "direct", "30 days"),
            item("C2", "unrelated"),
            coverage="insufficient",
        ),
    )
    assert decision.status == "insufficient"


def test_preserve_qualification():
    value = example()
    text = "Payment requires invoice approval."
    value.result.claims[1].text = text
    value.result.citations[1].content = text
    value.verification.assessments[1].quotes[0].text = text
    decision = review_to_decision(
        value,
        review(item("C1", "direct", "30 days"), item("C2", "qualification")),
    )
    assert decision.claim_ids == ["C1", "C2"]


@pytest.mark.parametrize("ids", [("C1", "C1"), ("C1", "C9"), ("C1",)])
def test_require_complete_assessment_set(ids):
    with pytest.raises(ModelInvalidOutput):
        review_to_decision(example(), review(*(item(i, "unrelated") for i in ids)))


def test_fabricated_span():
    with pytest.raises(ModelInvalidOutput):
        review_to_decision(
            example(),
            review(
                item("C1", "direct", "99 days"),
                item("C2", "unrelated"),
            ),
        )


def test_unrelated_must_not_have_span():
    with pytest.raises(ModelInvalidOutput):
        review_to_decision(
            example(),
            review(
                item("C1", "direct", "30 days"),
                item("C2", "unrelated", "45 days"),
            ),
        )


def test_wire_uses_independent_model_and_exact_ids():
    response = Mock()
    response.json.return_value = {
        "done": True,
        "message": {
            "content": review(
                item("C1", "direct", "30 days"),
                item("C2", "unrelated"),
            ).model_dump_json()
        },
    }
    with patch.object(relevance.httpx, "Client") as client:
        post = client.return_value.__enter__.return_value.post
        post.return_value = response
        decision = relevance.select_relevant_claims(example())
        payload = post.call_args.kwargs["json"]
    assert payload["model"] == relevance.RELEVANCE_MODEL
    assert payload["format"]["$defs"]["ClaimRelevance"]["properties"]["claim_id"][
        "enum"
    ] == ["C1", "C2"]
    assert decision.claim_ids == ["C1"]
