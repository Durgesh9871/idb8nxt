import asyncio
import mimetypes
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.model import Document, DocumentChunk
from backend.repositories.document import DocumentRepository
from backend.repositories.document_chunk import DocumentChunkRepository
from backend.schema.document import DocumentIngestionResult
from rag.ingestion.pipeline import (
    DocumentPreparationPipeline,
    document_preparation_pipeline,
)


class DocumentIngestionService:
    def __init__(
        self,
        preparation_pipeline: DocumentPreparationPipeline,
    ) -> None:
        self.preparation_pipeline = preparation_pipeline

    async def ingest(
        self,
        db: AsyncSession,
        *,
        file_path: Path,
        guest_session_id: uuid.UUID | None,
        visibility: str,
        source_type: str,
    ) -> DocumentIngestionResult:
        self._validate_ownership(
            guest_session_id=guest_session_id,
            visibility=visibility,
        )

        prepared = await asyncio.to_thread(
            self.preparation_pipeline.prepare,
            file_path,
        )

        duplicate_file = await DocumentRepository.find_by_file_checksum(
            db,
            guest_session_id=guest_session_id,
            checksum=prepared.file_checksum,
        )

        if duplicate_file:
            return DocumentIngestionResult(
                document_id=duplicate_file.id,
                is_duplicate=True,
                duplicate_reason="FILE_CHECKSUM",
                chunk_count=await self._count_chunks(
                    db,
                    duplicate_file.id,
                ),
                processing_status=duplicate_file.processing_status,
            )

        duplicate_text = await DocumentRepository.find_by_text_checksum(
            db,
            guest_session_id=guest_session_id,
            text_checksum=prepared.text_checksum,
        )

        if duplicate_text:
            return DocumentIngestionResult(
                document_id=duplicate_text.id,
                is_duplicate=True,
                duplicate_reason="TEXT_CHECKSUM",
                chunk_count=await self._count_chunks(
                    db,
                    duplicate_text.id,
                ),
                processing_status=duplicate_text.processing_status,
            )

        mime_type = (
            mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
        )

        document = Document(
            guest_session_id=guest_session_id,
            name=file_path.stem,
            original_filename=file_path.name,
            checksum=prepared.file_checksum,
            text_checksum=prepared.text_checksum,
            mime_type=mime_type,
            file_size_bytes=file_path.stat().st_size,
            storage_path=str(file_path),
            source_type=source_type,
            visibility=visibility,
            processing_status="CHUNKING",
            page_count=prepared.page_count,
            document_metadata={
                "extension": file_path.suffix.lower(),
            },
        )

        try:
            await DocumentRepository.add(db, document)

            database_chunks = [
                self._build_chunk(
                    document_id=document.id,
                    chunk=chunk,
                )
                for chunk in prepared.chunks
            ]

            await DocumentChunkRepository.add_many(
                db,
                database_chunks,
            )

            # The next stage will generate embeddings and index Pinecone.
            document.processing_status = "EMBEDDING"

            await db.commit()
            await db.refresh(document)

        except Exception:
            await db.rollback()
            raise

        return DocumentIngestionResult(
            document_id=document.id,
            is_duplicate=False,
            duplicate_reason=None,
            chunk_count=len(database_chunks),
            processing_status=document.processing_status,
        )

    async def _count_chunks(
        self,
        db: AsyncSession,
        document_id: uuid.UUID,
    ) -> int:
        chunks = await DocumentChunkRepository.list_by_document(
            db,
            document_id,
        )
        return len(chunks)

    @staticmethod
    def _build_chunk(
        *,
        document_id: uuid.UUID,
        chunk,
    ) -> DocumentChunk:
        chunk_id = uuid.uuid4()
        metadata = DocumentIngestionService._json_safe_metadata(chunk.metadata)

        start_offset = metadata.get("start_index")
        end_offset = (
            start_offset + len(chunk.page_content)
            if isinstance(start_offset, int)
            else None
        )

        return DocumentChunk(
            id=chunk_id,
            document_id=document_id,
            chunk_index=metadata["chunk_index"],
            content=chunk.page_content,
            content_hash=metadata["content_hash"],
            page_number=metadata.get("page_number"),
            section_title=metadata.get("section_title"),
            start_offset=start_offset,
            end_offset=end_offset,
            token_count=None,
            pinecone_vector_id=str(chunk_id),
            vector_status="PENDING",
            chunk_metadata=metadata,
        )

    @staticmethod
    def _json_safe_metadata(
        metadata: dict[str, Any],
    ) -> dict[str, Any]:
        safe_metadata: dict[str, Any] = {}

        for key, value in metadata.items():
            if value is None or isinstance(
                value,
                (str, int, float, bool),
            ):
                safe_metadata[key] = value
            else:
                safe_metadata[key] = str(value)

        return safe_metadata

    @staticmethod
    def _validate_ownership(
        *,
        guest_session_id: uuid.UUID | None,
        visibility: str,
    ) -> None:
        if visibility == "SYSTEM" and guest_session_id is not None:
            raise ValueError("SYSTEM documents cannot have a guest owner.")

        if visibility == "PRIVATE" and guest_session_id is None:
            raise ValueError("PRIVATE documents require a guest owner.")

        if visibility not in {"SYSTEM", "PRIVATE"}:
            raise ValueError(f"Unsupported visibility: {visibility}")


document_ingestion_service = DocumentIngestionService(
    preparation_pipeline=document_preparation_pipeline,
)
