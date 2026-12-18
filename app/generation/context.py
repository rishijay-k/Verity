from app.generation.config import CONTEXT_CHAR_BUDGET
from app.generation.models import Evidence
from app.reranking.models import RerankedHit


def build_context(
    hits: list[RerankedHit], char_budget: int = CONTEXT_CHAR_BUDGET
) -> list[Evidence]:
    if char_budget <= 0:
        raise ValueError("Invalid context budget")
    selected = []
    used = 0
    seen = set()
    for hit in hits:
        if hit.chunk_id in seen or not hit.content.strip():
            continue
        size = len(hit.content)
        if used + size > char_budget:
            continue
        selected.append(
            Evidence(
                evidence_id=f"E{len(selected) + 1}",
                chunk_id=hit.chunk_id,
                document_id=hit.document_id,
                content=hit.content,
                locator=hit.locator,
                page=hit.page,
                heading=hit.heading,
                start_offset=hit.start_offset,
                end_offset=hit.end_offset,
                sources=hit.sources,
            )
        )
        seen.add(hit.chunk_id)
        used += size
    return selected
