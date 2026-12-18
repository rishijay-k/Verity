from fastapi import APIRouter

from app.reranking.models import (
    RerankRequest,
    RerankResponse,
)
from app.reranking.service import reranked_search

router = APIRouter(
    prefix="/v1",
    tags=["Neural Reranking"],
)


@router.post(
    "/search/rerank",
    response_model=RerankResponse,
)
def rerank_route(
    request: RerankRequest,
) -> RerankResponse:
    return reranked_search(request)
