import httpx

from app.generation.config import (
    CONNECT_TIMEOUT,
    CONTEXT_WINDOW,
    GENERATION_TIMEOUT,
    MAX_OUTPUT_TOKENS,
    OLLAMA_MODEL,
    OLLAMA_URL,
    TEMPERATURE,
)
from app.generation.models import AnswerDraft, Evidence
from app.generation.prompt import build_messages


class ModelUnavailable(RuntimeError):
    pass


class ModelTimeout(RuntimeError):
    pass


class ModelInvalidOutput(RuntimeError):
    pass


def generate_draft(query: str, evidence: list[Evidence]) -> AnswerDraft:
    payload = {
        "model": OLLAMA_MODEL,
        "messages": build_messages(query, evidence),
        "stream": False,
        "format": AnswerDraft.model_json_schema(),
        "options": {
            "temperature": TEMPERATURE,
            "num_ctx": CONTEXT_WINDOW,
            "num_predict": MAX_OUTPUT_TOKENS,
        },
        "keep_alive": "5m",
    }
    timeout = httpx.Timeout(GENERATION_TIMEOUT, connect=CONNECT_TIMEOUT)
    try:
        with httpx.Client(timeout=timeout, trust_env=False) as client:
            response = client.post(f"{OLLAMA_URL}/api/chat", json=payload)
            response.raise_for_status()
    except httpx.TimeoutException as exc:
        raise ModelTimeout("Local model timed out") from exc
    except httpx.HTTPError as exc:
        raise ModelUnavailable("Local model unavailable") from exc
    try:
        data = response.json()
        if data.get("done") is not True or data.get("done_reason") == "length":
            raise ValueError("Incomplete response")
        return AnswerDraft.model_validate_json(data["message"]["content"])
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        raise ModelInvalidOutput("Invalid structured model response") from exc
