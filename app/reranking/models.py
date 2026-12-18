from pydantic import BaseModel, Field, model_validator

from app.reranking.config import (
    DEFAULT_CANDIDATES,
    DEFAULT_RESULTS,
)
from app.retrieval.models import (
    SearchHit,
    SearchRequest,
)


class RerankRequest(SearchRequest):
    limit: int = Field(
        default=DEFAULT_RESULTS,
        ge=1,
        le=20,
    )

    candidate_limit: int = Field(
        default=DEFAULT_CANDIDATES,
        ge=1,
        le=50,
    )

    @model_validator(mode="after")
    def validate_candidate_limit(self):
        if self.candidate_limit < self.limit:
            raise ValueError("candidate_limit must be >= limit")

        return self


class RerankedHit(SearchHit):
    original_rank: int
    rerank_score: float


class RerankResponse(BaseModel):
    query: str
    model: str
    mode: str
    candidate_count: int
    result_count: int
    retrieval_ms: float
    reranking_ms: float
    rank_basis: str = "cross_encoder"
    results: list[RerankedHit]
