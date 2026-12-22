from typing import Literal

from pydantic import BaseModel, Field, field_validator


class LLMExtractedClaim(BaseModel):
    claim: str = Field(min_length=1)
    source_quote: str = Field(min_length=1)


class LLMClaimExtractionResult(BaseModel):
    claims: list[LLMExtractedClaim] = Field(default_factory=list)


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

    @field_validator("confidence", mode="before")
    @classmethod
    def normalize_confidence(cls, value: object) -> object:
        if isinstance(value, str):
            qualitative = {
                "low": 0.3,
                "medium": 0.6,
                "moderate": 0.6,
                "high": 0.9,
            }
            normalized = value.strip().lower()
            if normalized in qualitative:
                return qualitative[normalized]
            try:
                return float(normalized)
            except ValueError:
                return value
        return value
