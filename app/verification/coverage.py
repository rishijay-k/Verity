"""Narrow, extractive coverage repair for explicit payment-term comparisons."""

import re

from app.verification.intent import SCOPES
from app.verification.models import VerifiedAnswer

QUESTION = re.compile(
    r"(?:compare|contrast)\s+([\w-]+)\s+(?:and|with|versus|vs\.?)\s+"
    r"([\w-]+)\s+(?:(supplier)\s+)?(?:invoice\s+)?payment\s+terms[?.]?",
    re.I,
)
RULE = re.compile(
    r"(?:all\s+)?(?P<scope>[\w-]+)\s+"
    r"(?P<subject>(?:supplier\s+)?invoices\s+(?:must be paid|are payable|are due)"
    r"|suppliers\s+(?:receive|may receive)\s+payment"
    r"|(?:supplier\s+)?payment(?:\s+(?:is due|is payable))?)\s+"
    r"(?:within|in)\s+\d+\s+(?:(?:calendar|business|working)\s+)?days?"
    r"(?:\s+(?:after|with)\s+(?:(?:invoice|finance|management)\s+)?approval"
    r"|\s+when approved by the (?:finance|management) department)?\.?",
    re.I,
)


def normalized(text: str) -> str:
    return " ".join(text.split()).casefold()


def sentences(text: str) -> set[str]:
    return {
        normalized(part).rstrip(".")
        for part in re.split(r"(?<=[.!?])\s+", text.strip())
        if part.strip()
    }


def scope_index(word: str) -> int | None:
    return next(
        (i for i, pattern in enumerate(SCOPES) if pattern.fullmatch(word)), None
    )


def exact_rule_ids(value: VerifiedAnswer, omitted: set[str]) -> list[str]:
    """Only restore entire, already verified, verbatim deadline sentences.

    No repair for unknown question forms, unsupported claims or paraphrases.
    This function does not create claims or alter the review's coverage status.
    """
    question = QUESTION.fullmatch(normalized(value.result.query))
    if not question or value.verification.status != "model_supported":
        return []
    sides = {scope_index(question[1]), scope_index(question[2])}
    if None in sides or len(sides) != 2:
        return []
    citations = {item.evidence_id: item for item in value.result.citations}
    restored = []
    for index, claim in enumerate(value.result.claims):
        key = f"C{index + 1}"
        if key not in omitted:
            continue
        text = normalized(claim.text)
        rule = RULE.fullmatch(text)
        if not rule or scope_index(rule["scope"]) not in sides:
            continue
        if question[3] and not re.search(r"\bsuppliers?\b", rule["subject"]):
            continue
        matches = [a for a in value.verification.assessments if a.claim_index == index]
        if len(matches) != 1 or matches[0].verdict != "supported":
            continue
        quotes = matches[0].quotes
        if not quotes or {q.evidence_id for q in quotes} != set(claim.evidence_ids):
            continue
        sentence = text.rstrip(".")
        # Match a complete sentence, not a substring of a longer statement.
        # Every cited passage must contain the entire normalized rule sentence.
        if all(
            q.evidence_id in citations
            and q.text in citations[q.evidence_id].content
            and sentence in sentences(q.text)
            and sentence in sentences(citations[q.evidence_id].content)
            for q in quotes
        ):
            restored.append(key)
    return restored
