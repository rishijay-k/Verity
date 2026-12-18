from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    Field,
    StringConstraints,
)

SearchMode = Literal["dense", "sparse", "hybrid"]

QueryText = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=2000,
    ),
]

SourceKey = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=512,
    ),
]


class SearchRequest(BaseModel):
    query: QueryText
    mode: SearchMode = "hybrid"
    limit: int = Field(default=10, ge=1, le=50)
    source_key: SourceKey | None = None


class SourceReference(BaseModel):
    source_key: str
    filename: str
    version: int


class SearchHit(BaseModel):
    rank: int
    chunk_id: str
    document_id: str
    content: str
    locator: str
    page: int | None
    heading: str | None
    start_offset: int
    end_offset: int
    score: float
    retrieval_ranks: dict[str, int]
    sources: list[SourceReference]


class SearchResponse(BaseModel):
    query: str
    mode: SearchMode
    result_count: int
    score_type: str = "rrf"
    results: list[SearchHit]
