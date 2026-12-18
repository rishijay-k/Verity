import re
from time import perf_counter

from app.generation.models import AnswerRequest, AnswerResponse
from app.generation.service import ABSTENTION, answer_question
from app.verification.judge import judge_answer
from app.verification.models import (
    VerificationDraft,
    VerificationReport,
    VerifiedAnswer,
)
from app.verification.relevance import apply_relevance_gate

NUMBER = re.compile(r"(?<![\w.])[-+]?\d+(?:[,.]\d+)*(?:%)?(?![\w])")


def check_assessments(
    answer: AnswerResponse, draft: VerificationDraft
) -> VerificationReport:
    count = len(answer.claims)
    by_index = {a.claim_index: a for a in draft.assessments}
    evidence = {e.evidence_id: e.content for e in answer.citations}

    def withheld(reason: str, passed: int = 0) -> VerificationReport:
        return VerificationReport(
            status="withheld",
            claims_checked=count,
            supported_claims=passed,
            reason=reason,
        )

    if (
        not count
        or len(by_index) != len(draft.assessments)
        or set(by_index) != set(range(count))
        or len(evidence) != len(answer.citations)
    ):
        return withheld("invalid_assessment_coverage")

    passed = 0
    for index, claim in enumerate(answer.claims):
        assessment = by_index[index]
        if assessment.verdict != "supported":
            return withheld(assessment.verdict, passed)
        expected = set(claim.evidence_ids)
        quoted = set()
        for quote in assessment.quotes:
            source = evidence.get(quote.evidence_id)
            if (
                quote.evidence_id not in expected
                or source is None
                or not quote.text.strip()
                or quote.text not in source
            ):
                return withheld("invalid_supporting_quote", passed)
            quoted.add(quote.evidence_id)
        if not expected or quoted != expected:
            return withheld("missing_supporting_quote", passed)
        # Conservative literal guard; semantic numeric equivalence is not inferred.
        numbers = set(NUMBER.findall(claim.text))
        quoted_numbers = {
            number
            for quote in assessment.quotes
            for number in NUMBER.findall(quote.text)
        }
        if not numbers.issubset(quoted_numbers):
            return withheld("numeric_evidence_mismatch", passed)
        passed += 1

    return VerificationReport(
        status="model_supported",
        claims_checked=count,
        supported_claims=passed,
        assessments=[by_index[i] for i in range(count)],
    )


def verify_answer(answer: AnswerResponse) -> VerifiedAnswer:
    if answer.status != "answered":
        return VerifiedAnswer(
            result=answer,
            verification=VerificationReport(
                status="not_applicable",
                claims_checked=0,
                supported_claims=0,
            ),
        )
    started = perf_counter()
    report = check_assessments(answer, judge_answer(answer))
    report.verification_ms = round((perf_counter() - started) * 1000, 3)
    if report.status != "model_supported":
        answer = answer.model_copy(
            update={
                "status": "insufficient_evidence",
                "verification_status": "not_applicable",
                "answer": ABSTENTION,
                "claims": [],
                "citations": [],
            }
        )
    return VerifiedAnswer(result=answer, verification=report)


def verified_answer(request: AnswerRequest) -> VerifiedAnswer:
    return apply_relevance_gate(verify_answer(answer_question(request)))
