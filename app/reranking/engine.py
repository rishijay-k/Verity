import math
from functools import cached_property
from threading import Lock

from fastembed.rerank.cross_encoder import TextCrossEncoder

from app.indexing.config import MODEL_CACHE
from app.reranking.config import (
    RERANK_BATCH_SIZE,
    RERANKER_MODEL,
)


class RerankingEngine:
    def __init__(self):
        self._lock = Lock()

    @cached_property
    def model(self):
        return TextCrossEncoder(
            model_name=RERANKER_MODEL,
            cache_dir=str(MODEL_CACHE),
            threads=2,
        )

    def score(
        self,
        query: str,
        documents: list[str],
    ) -> list[float]:

        if not documents:
            return []

        with self._lock:
            scores = [
                float(score)
                for score in self.model.rerank(
                    query,
                    documents,
                    batch_size=RERANK_BATCH_SIZE,
                )
            ]

        if len(scores) != len(documents):
            raise RuntimeError("Reranker score count mismatch")

        if not all(math.isfinite(score) for score in scores):
            raise RuntimeError("Non-finite reranking score")

        return scores
