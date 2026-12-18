from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.reranking.models import RerankRequest
from app.retrieval.models import SourceReference


class AnswerRequest(RerankRequest):
    limit: int = Field(default=5, ge=1, le=8)


class DraftClaim(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=1500)
    evidence_ids: list[str] = Field(min_length=1, max_length=8)


class AnswerDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["answered", "insufficient_evidence"]
    claims: list[DraftClaim] = Field(max_length=10)


class Evidence(BaseModel):
    evidence_id: str
    chunk_id: str
    document_id: str
    content: str
    locator: str
    page: int | None
    heading: str | None
    start_offset: int
    end_offset: int
    sources: list[SourceReference]


class AnswerResponse(BaseModel):
    query: str
    model: str
    status: Literal["answered", "insufficient_evidence"]
    verification_status: Literal["references_only", "not_applicable"]
    answer: str
    claims: list[DraftClaim]
    citations: list[Evidence]
    retrieved_candidates: int
    context_passages: int
    retrieval_ms: float
    reranking_ms: float
    generation_ms: float
