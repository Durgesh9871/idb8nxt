import logging
import uuid

from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.model import Document
from backend.repositories.document import DocumentRepository
from backend.repositories.document_chunk import DocumentChunkRepository
from backend.schema.document import (
    DocumentIngestionResult,
    DocumentResponse,
    DocumentUploadResponse,
)
from backend.services.document_ingestion import document_ingestion_service
from backend.services.file_storage import DocumentFileStorage, document_file_storage
from rag.vectorstore.pinecone_store import PineconeVectorStore, pinecone_vector_store


logger = logging.getLogger(__name__)


class DocumentNotFoundError(LookupError):
    pass


class DocumentBusyError(RuntimeError):
    pass


class DocumentRetryNotAllowedError(RuntimeError):
    pass


class DocumentManagementService:
    def __init__(
        self,
        storage: DocumentFileStorage,
        vector_store: PineconeVectorStore,
    ) -> None:
        self.storage = storage
        self.vector_store = vector_store

    async def list_documents(
        self,
        db: AsyncSession,
        guest_session_id: uuid.UUID,
    ) -> list[DocumentResponse]:
        rows = await DocumentRepository.list_accessible(db, guest_session_id)
        return [self._to_response(document, count) for document, count in rows]

    async def get_document(
        self,
        db: AsyncSession,
        *,
        document_id: uuid.UUID,
        guest_session_id: uuid.UUID,
    ) -> DocumentResponse:
        row = await DocumentRepository.find_accessible_with_chunk_count(
            db,
            document_id=document_id,
            guest_session_id=guest_session_id,
        )
        if row is None:
            raise DocumentNotFoundError("Document was not found or is not accessible.")
        return self._to_response(*row)

    async def upload_document(
        self,
        db: AsyncSession,
        *,
        upload: UploadFile,
        guest_session_id: uuid.UUID,
    ) -> tuple[DocumentUploadResponse, DocumentIngestionResult]:
        stored = await self.storage.save(upload, guest_session_id)
        try:
            result = await document_ingestion_service.ingest(
                db,
                file_path=stored.path,
                original_filename=stored.original_filename,
                guest_session_id=guest_session_id,
                visibility="PRIVATE",
                source_type="UPLOAD",
                storage_path=stored.storage_key,
            )
        except Exception:
            await self.storage.remove(stored.storage_key)
            raise
        finally:
            await self.storage.cleanup_temporary(stored.path)

        if result.is_duplicate:
            await self.storage.remove(stored.storage_key)
        document = await self.get_document(
            db,
            document_id=result.document_id,
            guest_session_id=guest_session_id,
        )
        return (
            DocumentUploadResponse(
                document=document,
                is_duplicate=result.is_duplicate,
                duplicate_reason=result.duplicate_reason,
            ),
            result,
        )

    async def prepare_retry(
        self,
        db: AsyncSession,
        *,
        document_id: uuid.UUID,
        guest_session_id: uuid.UUID,
    ) -> Document:
        document = await DocumentRepository.find_owned_private(
            db,
            document_id=document_id,
            guest_session_id=guest_session_id,
        )
        if document is None:
            raise DocumentNotFoundError("Private document was not found.")
        if document.processing_status != "FAILED":
            raise DocumentRetryNotAllowedError("Only failed documents can be retried.")
        document.processing_status = "EMBEDDING"
        document.processing_error = None
        await db.commit()
        return document

    async def delete_document(
        self,
        db: AsyncSession,
        *,
        document_id: uuid.UUID,
        guest_session_id: uuid.UUID,
    ) -> None:
        document = await DocumentRepository.find_owned_private(
            db,
            document_id=document_id,
            guest_session_id=guest_session_id,
        )
        if document is None:
            raise DocumentNotFoundError("Private document was not found.")
        if document.processing_status in {"PARSING", "CHUNKING", "EMBEDDING", "INDEXING"}:
            raise DocumentBusyError("Document cannot be deleted while processing.")

        chunks = await DocumentChunkRepository.list_by_document(db, document.id)
        vector_ids = [
            chunk.pinecone_vector_id or str(chunk.id)
            for chunk in chunks
        ]
        await self.vector_store.delete_ids(vector_ids)
        await DocumentRepository.delete_by_id(db, document.id)
        await db.commit()

        try:
            await self.storage.remove(document.storage_path)
        except Exception:
            logger.exception(
                "Document row was deleted but stored file cleanup failed",
                extra={"document_id": str(document.id)},
            )

    @staticmethod
    def _to_response(document: Document, chunk_count: int) -> DocumentResponse:
        return DocumentResponse(
            id=document.id,
            name=document.name,
            original_filename=document.original_filename,
            mime_type=document.mime_type,
            file_size_bytes=document.file_size_bytes,
            source_type=document.source_type,
            visibility=document.visibility,
            processing_status=document.processing_status,
            processing_error=document.processing_error,
            page_count=document.page_count,
            chunk_count=chunk_count,
            is_default=document.visibility == "SYSTEM",
            can_delete=document.visibility == "PRIVATE",
            created_at=document.created_at,
            updated_at=document.updated_at,
        )


document_management_service = DocumentManagementService(
    storage=document_file_storage,
    vector_store=pinecone_vector_store,
)
