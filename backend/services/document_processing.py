import logging
import uuid

from backend.database.session import AsyncSessionLocal
from backend.repositories.document import DocumentRepository
from backend.services.vector_indexing import vector_indexing_service


logger = logging.getLogger(__name__)


class DocumentProcessingService:
    async def index_document(self, document_id: uuid.UUID) -> None:
        async with AsyncSessionLocal() as db:
            document = await DocumentRepository.find_by_id(db, document_id)
            if document is None or document.processing_status not in {"EMBEDDING", "FAILED"}:
                return
            try:
                await vector_indexing_service.index_document(db, document)
            except Exception:
                logger.exception(
                    "Background document indexing failed",
                    extra={"document_id": str(document_id)},
                )


document_processing_service = DocumentProcessingService()
