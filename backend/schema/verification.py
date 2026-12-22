import uuid
from typing import Literal

from pydantic import BaseModel, Field


Verdict = Literal[
    "SUPPORTED",
    "PARTIALLY_SUPPORTED",
    "UNSUPPORTED",
    "CONTRADICTED",
    "NOT_VERIFIABLE",
]


class VerificationRequest(BaseModel):
    document_id: uuid.UUID
    answer_text: str = Field(min_length=1)


class EvidenceResponse(BaseModel):
    chunk_id: uuid.UUID
    content: str
    page_number: int | None
    section_title: str | None
    fused_score: float
    reranker_score: float | None


class ClaimVerificationResponse(BaseModel):
    claim_index: int
    claim_text: str
    start_offset: int
    end_offset: int
    verdict: Verdict
    explanation: str
    confidence: float = Field(ge=0.0, le=1.0)
    evidence: list[EvidenceResponse]


class VerificationResponse(BaseModel):
    verification_id: uuid.UUID
    document_id: uuid.UUID
    overall_verdict: Literal["SUPPORTED", "PARTIALLY_SUPPORTED", "NEEDS_REVIEW", "NO_CLAIMS"]
    support_score: float = Field(ge=0.0, le=1.0)
    total_claims: int
    verdict_counts: dict[str, int]
    claims: list[ClaimVerificationResponse]
