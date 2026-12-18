import pytest
from test_answerability import item, review
from test_relevance import example

from app.verification.intent import explicit_intent
from app.verification.relevance import apply_decision, review_to_decision


def scenario(question, first, second):
    value = example()
    value.result.query = question
    for i, text in enumerate([first, second]):
        value.result.claims[i].text = text
        value.result.citations[i].content = text
        value.verification.assessments[i].quotes[0].text = text
    return value


def test_observed_mismatched_qualification():
    value = example()
    verdict = review_to_decision(
        value,
        review(
            item("C1", "direct", "30 days"),
            item("C2", "qualification", scope=False, attribute=False),
        ),
    )
    result = apply_decision(value, verdict)
    assert result.result.answer == "Standard payment within 30 days. [E1]"
    assert len(result.result.citations) == 1
    assert len(result.verification.assessments) == 1


def test_reviewer_cannot_override_scope():
    verdict = review_to_decision(
        example(),
        review(
            item("C1", "unrelated"),
            item("C2", "direct", "45 days"),
        ),
    )
    assert verdict.status == "insufficient"


def test_reviewer_cannot_substitute_deadline_for_discount():
    value = example()
    value.result.query = "What is the early settlement rebate?"
    verdict = review_to_decision(
        value,
        review(
            item("C1", "direct", "30 days"),
            item("C2", "unrelated"),
        ),
    )
    assert verdict.status == "insufficient"


def test_genuine_discount_passes_with_unseen_value():
    value = scenario(
        "What early payment rebate is offered?",
        "A 3% early settlement discount is available within 10 days.",
        "Invoices are payable in 21 days.",
    )
    verdict = review_to_decision(
        value,
        review(
            item("C1", "direct", "3%"),
            item("C2", "unrelated"),
        ),
    )
    assert verdict.claim_ids == ["C1"]


def test_quote_must_support_attribute_not_just_claim():
    value = scenario(
        "What discount applies?", "Discount is 3%.", "Payment is due in 8 days."
    )
    value.verification.assessments[0].quotes[0].text = "Interest is 3%."
    verdict = review_to_decision(
        value,
        review(
            item("C1", "direct", "3%"),
            item("C2", "unrelated"),
        ),
    )
    assert verdict.status == "insufficient"


def test_foreign_and_domestic_scope_with_different_amounts():
    value = scenario(
        "What are domestic invoice settlement terms?",
        "Domestic invoices settle in 17 days.",
        "Overseas invoices settle in 52 days.",
    )
    verdict = review_to_decision(
        value,
        review(
            item("C1", "direct", "17 days"),
            item("C2", "direct", "52 days"),
        ),
    )
    assert verdict.claim_ids == ["C1"]


def test_international_question_does_not_take_standard_answer():
    value = scenario(
        "What is the overseas payment deadline?",
        "Domestic payments are due in 17 days.",
        "Standard payments are due in 21 days.",
    )
    verdict = review_to_decision(
        value,
        review(
            item("C1", "direct", "17 days"),
            item("C2", "direct", "21 days"),
        ),
    )
    assert verdict.status == "insufficient"


def test_do_not_discard_explicit_exception():
    value = scenario(
        "What are standard payment terms?",
        "Standard payment is within 18 days.",
        "Except international payments, which require approval.",
    )
    verdict = review_to_decision(
        value,
        review(
            item("C1", "direct", "18 days"),
            item("C2", "qualification", scope=False),
        ),
    )
    assert verdict.status == "insufficient"


@pytest.mark.parametrize(
    "question",
    [
        "Compare domestic and international payment terms.",
        "What are the discounts and shipping costs?",
        "What is the recovery time objective?",
        "What are all standard payment terms?",
    ],
)
def test_composite_or_unknown_intent_uses_semantic_reviewer(question):
    assert explicit_intent(question) is None


def test_comparison_not_reduced_to_one_scope():
    value = example()
    value.result.query = "Compare standard and international payment terms."
    verdict = review_to_decision(
        value,
        review(
            item("C1", "direct", "30 days"),
            item("C2", "direct", "45 days"),
        ),
    )
    assert verdict.claim_ids == ["C1", "C2"]
