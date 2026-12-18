"""Conservative checks for explicit, single-intent financial questions.

These rules constrain verified claims; they do not infer missing answers.
Unknown or composite intents remain subject to the semantic reviewer.
"""

import re
from dataclasses import dataclass

from app.verification.models import VerifiedAnswer

ANSWERABILITY_REVISION = "answerability-v5-exact-coverage"

MULTI_INTENT = re.compile(
    r"\b(compare|contrast|versus|vs|difference|both|and|or|except|unless|"
    r"exception\w*|summari[sz]e|all|different)\b",
    re.I,
)
DISCOUNT = re.compile(r"\b(discounts?|rebates?|price reductions?)\b", re.I)
PAYMENT = re.compile(
    r"\b(pay(?:ment|ments|able|ing)?|paid|settle(?:ment|ments|d)?|"
    r"invoices?)\b",
    re.I,
)
TERMS = re.compile(r"\b(terms?|deadlines?|due dates?|periods?|timeframes?)\b", re.I)
SCOPES = (
    re.compile(r"\b(standard|regular|routine|ordinary)\b", re.I),
    re.compile(r"\b(international|overseas|foreign|cross-border)\b", re.I),
    re.compile(r"\b(domestic|in-country)\b", re.I),
)
# Do not silently discard claims that explicitly state exceptions.
QUALIFIER = re.compile(r"\b(except|unless|otherwise|however|exception\w*)\b", re.I)


@dataclass(frozen=True)
class Intent:
    attribute: re.Pattern[str]
    scope: re.Pattern[str] | None = None

    def matches(self, text: str) -> bool:
        return bool(self.attribute.search(text)) and (
            self.scope is None or bool(self.scope.search(text))
        )

    def opposite_scope(self, text: str) -> bool:
        if self.scope is None or self.scope.search(text) or QUALIFIER.search(text):
            return False
        return any(p.search(text) for p in SCOPES if p is not self.scope)


def explicit_intent(question: str) -> Intent | None:
    if MULTI_INTENT.search(question):
        return None
    scopes = [pattern for pattern in SCOPES if pattern.search(question)]
    if len(scopes) > 1:
        return None
    scope = scopes[0] if scopes else None
    if DISCOUNT.search(question):
        return Intent(DISCOUNT, scope)
    if scope is not None and PAYMENT.search(question) and TERMS.search(question):
        return Intent(PAYMENT, scope)
    return None


def claim_matches_intent(value: VerifiedAnswer, index: int, intent: Intent) -> bool:
    claim = value.result.claims[index]
    if not intent.matches(claim.text):
        return False
    # Require the requested attribute and scope to coexist in a verified quote.
    # A topic mention elsewhere in a retrieved passage does not suffice.
    return any(
        intent.matches(quote.text)
        for assessment in value.verification.assessments
        if assessment.claim_index == index and assessment.verdict == "supported"
        for quote in assessment.quotes
    )
