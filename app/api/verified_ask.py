from fastapi import APIRouter, HTTPException

from app.generation.models import AnswerRequest
from app.generation.ollama_client import (
    ModelInvalidOutput,
    ModelTimeout,
    ModelUnavailable,
)
from app.verification.models import VerifiedAnswer
from app.verification.service import verified_answer

router = APIRouter(prefix="/v1", tags=["Evidence Verification"])


@router.post("/ask/verified", response_model=VerifiedAnswer)
def verified_ask(request: AnswerRequest) -> VerifiedAnswer:
    try:
        return verified_answer(request)
    except ModelTimeout as exc:
        raise HTTPException(504, "Model timed out") from exc
    except ModelUnavailable as exc:
        raise HTTPException(503, "Model unavailable") from exc
    except ModelInvalidOutput as exc:
        raise HTTPException(502, "Model output failed validation") from exc
