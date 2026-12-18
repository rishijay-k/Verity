from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class FusedCandidate:
    chunk_id: str
    score: float
    retrieval_ranks: dict[str, int]


def reciprocal_rank_fusion(
    rankings: dict[str, list[str]],
    k: int = 60,
) -> list[FusedCandidate]:

    if k <= 0:
        raise ValueError("RRF constant must be positive")

    ranks: dict[str, dict[str, int]] = {}

    for method, chunk_ids in rankings.items():
        unique_ids = dict.fromkeys(chunk_ids)

        for rank, chunk_id in enumerate(unique_ids, start=1):
            ranks.setdefault(chunk_id, {})[method] = rank

    candidates = [
        FusedCandidate(
            chunk_id=chunk_id,
            score=sum(1 / (k + rank) for rank in method_ranks.values()),
            retrieval_ranks=method_ranks,
        )
        for chunk_id, method_ranks in ranks.items()
    ]

    return sorted(
        candidates,
        key=lambda item: (
            -item.score,
            item.chunk_id,
        ),
    )
