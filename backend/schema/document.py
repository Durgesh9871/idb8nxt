import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from pydantic import BaseModel


@dataclass(slots=True)
class DocumentIngestionResult:
    document_id: uuid.UUID
    is_duplicate: bool
    duplicate_reason: str | None
    chunk_count: int
    processing_status: str


class DocumentResponse(BaseModel):
    id: uuid.UUID
    name: str
    original_filename: str
    mime_type: str
    file_size_bytes: int
    source_type: str
    visibility: Literal["SYSTEM", "PRIVATE"]
    processing_status: str
    processing_error: str | None
    page_count: int | None
    chunk_count: int
    is_default: bool
    can_delete: bool
    created_at: datetime
    updated_at: datetime


class DocumentListResponse(BaseModel):
    items: list[DocumentResponse]
    total: int


class DocumentUploadResponse(BaseModel):
    document: DocumentResponse
    is_duplicate: bool
    duplicate_reason: str | None


class DocumentRetryResponse(BaseModel):
    document_id: uuid.UUID
    processing_status: str
