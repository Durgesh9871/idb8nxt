import uuid
from dataclasses import dataclass
from typing import Any


@dataclass(slots=True)
class DenseMatch:
    chunk_id: uuid.UUID
    score: float
    rank: int
    metadata: dict[str, Any]


@dataclass(slots=True)
class RetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    content: str
    score: float
    rank: int
    page_number: int | None
    section_title: str | None
    metadata: dict[str, Any]


@dataclass(slots=True)
class HybridRetrievedChunk:
    chunk_id: uuid.UUID
    document_id: uuid.UUID
    content: str
    fused_score: float
    dense_rank: int | None
    sparse_rank: int | None
    dense_score: float | None
    sparse_score: float | None
    page_number: int | None
    section_title: str | None
    metadata: dict[str, Any]
    reranker_score: float | None = None
