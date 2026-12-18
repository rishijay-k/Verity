from fastapi import APIRouter

from app.retrieval.models import (
    SearchRequest,
    SearchResponse,
)
from app.retrieval.service import search

router = APIRouter(
    prefix="/v1",
    tags=["Retrieval"],
)


@router.post(
    "/search",
    response_model=SearchResponse,
)
def search_route(
    request: SearchRequest,
) -> SearchResponse:
    return search(request)
