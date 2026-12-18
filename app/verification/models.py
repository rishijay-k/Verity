from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.generation.models import AnswerResponse


class Quote(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_id: str
    text: str = Field(min_length=1, max_length=2000)


class Assessment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    claim_index: int = Field(ge=0, le=9)
    verdict: Literal["supported", "contradicted", "insufficient"]
    quotes: list[Quote] = Field(max_length=8)


class VerificationDraft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    assessments: list[Assessment] = Field(max_length=10)


class VerificationReport(BaseModel):
    status: Literal["model_supported", "withheld", "not_applicable"]
    claims_checked: int
    supported_claims: int
    reason: str | None = None
    verification_ms: float = 0
    assessments: list[Assessment] = Field(default_factory=list)


class VerifiedAnswer(BaseModel):
    result: AnswerResponse
    verification: VerificationReport
