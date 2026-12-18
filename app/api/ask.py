from fastapi import APIRouter, HTTPException

from app.generation.models import AnswerRequest, AnswerResponse
from app.generation.ollama_client import (
    ModelInvalidOutput,
    ModelTimeout,
    ModelUnavailable,
)
from app.generation.service import answer_question

router = APIRouter(prefix="/v1", tags=["Answer Generation"])


@router.post("/ask", response_model=AnswerResponse)
def ask_route(request: AnswerRequest) -> AnswerResponse:
    try:
        return answer_question(request)
    except ModelTimeout as exc:
        raise HTTPException(504, "Local model timed out") from exc
    except ModelUnavailable as exc:
        raise HTTPException(503, "Local model unavailable") from exc
    except ModelInvalidOutput as exc:
        raise HTTPException(502, "Generated answer failed validation") from exc
