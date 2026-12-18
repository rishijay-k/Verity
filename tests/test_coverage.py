import pytest
from test_comparison import decode, payload, row, scenario

from app.verification.coverage import exact_rule_ids
from app.verification.relevance import apply_decision

RULE = "International suppliers receive payment within 47 calendar days after approval."


def omitted_rule(text=RULE):
    value = scenario()
    value.result.query = "Compare standard and international supplier payment terms."
    for i, claim in enumerate(value.result.claims[:2]):
        claim.text = claim.text.replace("payment", "supplier payment")
        value.result.citations[i].content = claim.text
        value.verification.assessments[i].quotes[0].text = claim.text
    value.result.claims[2].text = text
    value.result.citations[2].content = "Supplier agreement. " + text
    value.verification.assessments[2].quotes[0].text = text
    return value


def excluded():
    body = payload()
    body["claims"]["C3"] = row("unrelated", "S0")
    body["claims"]["C3"]["scope_matches"] = False
    body["claims"]["C3"]["attribute_matches"] = False
    return body


def test_restores_omitted_exact_rule_with_unseen_deadline():
    value = omitted_rule()
    decision = decode(value, excluded())
    assert decision.claim_ids == ["C1", "C2", "C3"]
    result = apply_decision(value, decision)
    assert result.result.claims == value.result.claims
    assert result.result.citations == value.result.citations
    assert result.verification.assessments == value.verification.assessments
    assert "47 calendar days after approval" in result.result.answer


@pytest.mark.parametrize(
    "text",
    [
        "International suppliers receive a discount within 47 calendar days.",
        "Domestic suppliers receive payment within 47 calendar days.",
        "International employees receive payment within 47 calendar days.",
        "International suppliers do not receive payment within 47 calendar days.",
        "International suppliers receive payment "
        "within 47 calendar days unless barred.",
    ],
)
def test_no_repair_for_other_attribute_scope_entity_or_complex_rule(text):
    assert not exact_rule_ids(omitted_rule(text), {"C3"})


def test_observed_agreement_with_full_passage_quote():
    value = omitted_rule(
        "International suppliers receive payment "
        "within 45 calendar days after approval."
    )
    value.result.citations[2].content = (
        "Fictional supplier agreement. Reference VERITYINV2049. "
        + value.result.claims[2].text
    )
    value.verification.assessments[2].quotes[0].text = value.result.citations[2].content
    assert decode(value, excluded()).claim_ids == ["C1", "C2", "C3"]


def test_no_repair_for_other_question():
    value = omitted_rule()
    value.result.query = "Compare supplier discounts and payment terms."
    assert not exact_rule_ids(value, {"C3"})


def test_no_repair_for_paraphrase_or_missing_quote():
    value = omitted_rule()
    value.verification.assessments[2].quotes[0].text = "Payment in 47 days."
    assert not exact_rule_ids(value, {"C3"})


def test_no_repair_for_partial_sentence():
    value = omitted_rule()
    value.result.citations[2].content = "Do not assume: " + RULE
    assert not exact_rule_ids(value, {"C3"})


def test_no_repair_for_unsupported_claim():
    value = omitted_rule()
    value.verification.assessments[2].verdict = "insufficient"
    assert not exact_rule_ids(value, {"C3"})


def test_no_repair_for_explicit_abstention():
    body = excluded()
    body["coverage"] = "insufficient"
    assert decode(omitted_rule(), body).status == "insufficient"


def test_no_repair_for_missing_side():
    body = excluded()
    body["claims"]["C2"] = row("unrelated", "S0")
    assert decode(omitted_rule(), body).status == "insufficient"


def test_no_repair_if_citation_not_present():
    value = omitted_rule()
    value.result.citations.pop()
    assert not exact_rule_ids(value, {"C3"})
