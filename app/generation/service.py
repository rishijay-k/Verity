import re
from time import perf_counter

from app.generation.config import OLLAMA_MODEL
from app.generation.context import build_context
from app.generation.models import AnswerDraft, AnswerRequest, AnswerResponse, Evidence
from app.generation.ollama_client import ModelInvalidOutput, generate_draft
from app.reranking.service import reranked_search

ABSTENTION = "The available evidence is insufficient to answer this question reliably."


def resolve_citations(draft: AnswerDraft, evidence: list[Evidence]) -> list[Evidence]:
    if draft.status == "insufficient_evidence":
        if draft.claims:
            raise ModelInvalidOutput("Abstention contains unexpected claims")
        return []
    if not draft.claims:
        raise ModelInvalidOutput("Answered response contains no claims")
    available = {item.evidence_id: item for item in evidence}
    used = {}
    for claim in draft.claims:
        if re.search(r"\[E\d+\]", claim.text):
            raise ModelInvalidOutput("Unexpected inline citation")
        for evidence_id in claim.evidence_ids:
            if evidence_id not in available:
                raise ModelInvalidOutput("Unknown evidence reference")
            used[evidence_id] = available[evidence_id]
    return list(used.values())


def render_answer(draft: AnswerDraft) -> str:
    if draft.status == "insufficient_evidence":
        return ABSTENTION
    sentences = []
    for claim in draft.claims:
        refs = " ".join(f"[{item}]" for item in dict.fromkeys(claim.evidence_ids))
        sentences.append(f"{claim.text} {refs}")
    return "\n".join(sentences)


def answer_question(request: AnswerRequest) -> AnswerResponse:
    retrieval = reranked_search(request)
    evidence = build_context(retrieval.results)
    generation_ms = 0.0
    if not evidence:
        draft = AnswerDraft(status="insufficient_evidence", claims=[])
    else:
        started = perf_counter()
        draft = generate_draft(request.query, evidence)
        generation_ms = round((perf_counter() - started) * 1000, 3)
    citations = resolve_citations(draft, evidence)
    return AnswerResponse(
        query=request.query,
        model=OLLAMA_MODEL,
        status=draft.status,
        verification_status=(
            "references_only" if draft.status == "answered" else "not_applicable"
        ),
        answer=render_answer(draft),
        claims=draft.claims,
        citations=citations,
        retrieved_candidates=retrieval.candidate_count,
        context_passages=len(evidence),
        retrieval_ms=retrieval.retrieval_ms,
        reranking_ms=retrieval.reranking_ms,
        generation_ms=generation_ms,
    )
