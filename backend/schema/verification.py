import uuid
from datetime import datetime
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
    created_at: datetime


class VerificationHistoryItem(BaseModel):
    verification_id: uuid.UUID
    document_id: uuid.UUID
    document_title: str
    answer_preview: str
    overall_verdict: Literal["SUPPORTED", "PARTIALLY_SUPPORTED", "NEEDS_REVIEW", "NO_CLAIMS"]
    support_score: float = Field(ge=0.0, le=1.0)
    total_claims: int = Field(ge=0)
    created_at: datetime


class VerificationHistoryListResponse(BaseModel):
    items: list[VerificationHistoryItem]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    page_size: int = Field(ge=1)


class VerificationHistoryDetailResponse(VerificationResponse):
    document_title: str
    answer_text: str


class VerificationStatsResponse(BaseModel):
    total_runs: int = Field(ge=0)
    total_claims: int = Field(ge=0)
    supported_claims: int = Field(ge=0)
    supported_claim_percentage: float = Field(ge=0.0, le=100.0)
    needs_review_runs: int = Field(ge=0)
    verdict_distribution: dict[str, int]
