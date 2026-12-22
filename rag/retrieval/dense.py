import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from backend.repositories.document_chunk import (
    DocumentChunkRepository,
)
from rag.embeddings.gateway import (
    LiteLLMEmbeddingGateway,
    embedding_gateway,
)
from rag.retrieval.types import RetrievedChunk
from rag.vectorstore.pinecone_store import (
    PineconeVectorStore,
    pinecone_vector_store,
)


class DenseRetriever:
    def __init__(
        self,
        embeddings: LiteLLMEmbeddingGateway,
        vector_store: PineconeVectorStore,
    ) -> None:
        self.embeddings = embeddings
        self.vector_store = vector_store

    async def retrieve(
        self,
        db: AsyncSession,
        *,
        query: str,
        document_id: uuid.UUID,
        top_k: int = 10,
    ) -> list[RetrievedChunk]:
        if not query.strip():
            raise ValueError("Retrieval query cannot be empty.")

        query_vector = await self.embeddings.embed_query(query.strip())

        response = await self.vector_store.query(
            vector=query_vector,
            document_id=str(document_id),
            top_k=top_k,
        )

        matches = self._extract_matches(response)

        chunk_ids = [uuid.UUID(self._match_value(match, "id")) for match in matches]

        database_chunks = await DocumentChunkRepository.get_by_ids(
            db,
            chunk_ids,
        )

        chunks_by_id = {chunk.id: chunk for chunk in database_chunks}

        results: list[RetrievedChunk] = []

        for rank, match in enumerate(matches, start=1):
            chunk_id = uuid.UUID(self._match_value(match, "id"))

            database_chunk = chunks_by_id.get(chunk_id)

            # Ignore stale Pinecone records whose database chunk
            # no longer exists.
            if database_chunk is None:
                continue

            score = float(self._match_value(match, "score"))

            metadata = self._match_value(
                match,
                "metadata",
                default={},
            )

            results.append(
                RetrievedChunk(
                    chunk_id=database_chunk.id,
                    document_id=database_chunk.document_id,
                    content=database_chunk.content,
                    score=score,
                    rank=rank,
                    page_number=database_chunk.page_number,
                    section_title=database_chunk.section_title,
                    metadata=dict(metadata or {}),
                )
            )

        return results

    @staticmethod
    def _extract_matches(response: Any) -> list[Any]:
        if isinstance(response, dict):
            return list(response.get("matches", []))

        return list(response.matches or [])

    @staticmethod
    def _match_value(
        match: Any,
        name: str,
        default: Any = None,
    ) -> Any:
        if isinstance(match, dict):
            return match.get(name, default)

        return getattr(match, name, default)


dense_retriever = DenseRetriever(
    embeddings=embedding_gateway,
    vector_store=pinecone_vector_store,
)
