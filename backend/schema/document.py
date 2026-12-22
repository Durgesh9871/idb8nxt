import uuid
from dataclasses import dataclass


@dataclass(slots=True)
class DocumentIngestionResult:
    document_id: uuid.UUID
    is_duplicate: bool
    duplicate_reason: str | None
    chunk_count: int
    processing_status: str
