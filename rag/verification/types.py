from typing import Literal

from pydantic import BaseModel, Field


class ExtractedClaim(BaseModel):
    text: str = Field(min_length=1)
    start_offset: int = Field(ge=0)
    end_offset: int = Field(gt=0)


class ClaimExtractionResult(BaseModel):
    claims: list[ExtractedClaim]


class ClaimJudgement(BaseModel):
    verdict: Literal[
        "SUPPORTED",
        "PARTIALLY_SUPPORTED",
        "UNSUPPORTED",
        "CONTRADICTED",
        "NOT_VERIFIABLE",
    ]
    explanation: str = Field(min_length=1, max_length=1000)
    evidence_chunk_ids: list[str] = Field(default_factory=list)
    confidence: float = Field(ge=0.0, le=1.0)
