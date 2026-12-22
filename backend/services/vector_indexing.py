import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from backend.database.model import Document, DocumentChunk
from backend.repositories.document_chunk import (
    DocumentChunkRepository,
)
from config import settings
from rag.embeddings.gateway import (
    LiteLLMEmbeddingGateway,
    embedding_gateway,
)
from rag.vectorstore.pinecone_store import (
    PineconeVectorStore,
    pinecone_vector_store,
)


class VectorIndexingService:
    def __init__(
        self,
        embeddings: LiteLLMEmbeddingGateway,
        vector_store: PineconeVectorStore,
    ) -> None:
        self.embeddings = embeddings
        self.vector_store = vector_store

    async def index_document(
        self,
        db: AsyncSession,
        document: Document,
    ) -> int:
        chunks = await DocumentChunkRepository.list_for_indexing(
            db,
            document.id,
        )

        if not chunks:
            return 0

        document.processing_status = "INDEXING"
        await db.commit()

        indexed_count = 0
        batch_size = settings.embedding_batch_size

        try:
            for start in range(0, len(chunks), batch_size):
                batch = chunks[start : start + batch_size]

                embeddings = await self.embeddings.embed_documents(
                    [chunk.content for chunk in batch]
                )

                records = [
                    self._build_record(
                        document=document,
                        chunk=chunk,
                        embedding=embedding,
                    )
                    for chunk, embedding in zip(
                        batch,
                        embeddings,
                        strict=True,
                    )
                ]

                await self.vector_store.upsert(records)

                await DocumentChunkRepository.mark_indexed(
                    db,
                    batch,
                )

                await db.commit()
                indexed_count += len(batch)

            document.processing_status = "INDEXED"
            document.processing_error = None
            await db.commit()

            return indexed_count

        except Exception as error:
            await db.rollback()

            failed_chunks = await DocumentChunkRepository.list_for_indexing(
                db,
                document.id,
            )

            await DocumentChunkRepository.mark_failed(
                db,
                failed_chunks,
            )

            document.processing_status = "FAILED"
            document.processing_error = str(error)[:2000]

            await db.commit()
            raise

    @staticmethod
    def _build_record(
        *,
        document: Document,
        chunk: DocumentChunk,
        embedding: list[float],
    ) -> dict:
        metadata: dict = {
            "document_id": str(document.id),
            "chunk_index": chunk.chunk_index,
            "visibility": document.visibility,
            "content_hash": chunk.content_hash,
        }

        if document.guest_session_id is not None:
            metadata["guest_session_id"] = str(document.guest_session_id)

        if chunk.page_number is not None:
            metadata["page_number"] = chunk.page_number

        if chunk.section_title:
            metadata["section_title"] = chunk.section_title

        return {
            "id": chunk.pinecone_vector_id or str(chunk.id),
            "values": embedding,
            "metadata": metadata,
        }


vector_indexing_service = VectorIndexingService(
    embeddings=embedding_gateway,
    vector_store=pinecone_vector_store,
)
